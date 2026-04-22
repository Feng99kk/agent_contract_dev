import asyncio
import logging
import mimetypes
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import quote, urlsplit
from uuid import uuid4

import pymysql
from fastapi import UploadFile
from fastapi.responses import StreamingResponse
from minio import Minio
from pymysql.cursors import DictCursor

from app.config import settings

logger = logging.getLogger("SaveFileService")


@dataclass
class FileUploadResult:
    success: bool
    file_info: Dict[str, Any]


class SaveFileService:
    BUCKET_NAME = "law-data"
    DATABASE_NAME = "test_db"
    TABLE_NAME = "law_file_data"
    SUPPORTED_EXTENSIONS = {
        ".doc": "doc",
        ".docx": "docx",
        ".json": "json",
        ".pdf": "pdf",
        ".txt": "txt",
        ".xls": "excel",
        ".xlsx": "excel",
    }
    CONTENT_TYPE_MAPPING = {
        ".doc": "application/msword",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".json": "application/json",
        ".pdf": "application/pdf",
        ".txt": "text/plain",
        ".xls": "application/vnd.ms-excel",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }

    _bucket_ready = False
    _table_ready = False
    _bucket_lock = threading.Lock()
    _table_lock = threading.Lock()
    _max_workers = max(8, min(32, (os.cpu_count() or 4) * 4))
    _executor = ThreadPoolExecutor(max_workers=_max_workers, thread_name_prefix="save-file")

    def __init__(self):
        minio_endpoint = os.getenv("MINIO_ENDPOINT", settings.MINIO_ENDPOINT)
        self.minio_access_key = os.getenv("MINIO_ACCESS_KEY", settings.MINIO_ACCESS_KEY)
        self.minio_secret_key = os.getenv("MINIO_SECRET_KEY", settings.MINIO_SECRET_KEY)
        configured_secure = str(os.getenv("MINIO_SECURE", settings.MINIO_SECURE)).lower() == "true"
        self.minio_endpoint, self.minio_secure = self._parse_minio_endpoint(minio_endpoint, configured_secure)
        self.mysql_host = os.getenv("MYSQL_HOST", "127.0.0.1")
        self.mysql_port = int(os.getenv("MYSQL_PORT", "3306"))
        self.mysql_user = os.getenv("MYSQL_USER", "root")
        self.mysql_password = os.getenv("MYSQL_PASSWORD", "123456")

    async def save_files(self, files: List[UploadFile], api_base_url: str) -> Dict[str, Any]:
        if not files:
            raise ValueError("上传文件不能为空")

        await asyncio.gather(
            asyncio.to_thread(self._ensure_bucket_exists),
            asyncio.to_thread(self._ensure_table_exists),
        )

        loop = asyncio.get_running_loop()
        tasks = [
            loop.run_in_executor(self._executor, self._save_single_file, file, api_base_url)
            for file in files
        ]

        try:
            results = await asyncio.gather(*tasks)
        finally:
            await asyncio.gather(*(file.close() for file in files), return_exceptions=True)

        success_files = [result.file_info for result in results if result.success]
        failed_files = [result.file_info for result in results if not result.success]

        return {
            "bucket_name": self.BUCKET_NAME,
            "total_count": len(files),
            "success_count": len(success_files),
            "failed_count": len(failed_files),
            "files": success_files,
            "failed_files": failed_files,
        }

    async def build_file_response(self, file_id: str, as_attachment: bool):
        file_record = await asyncio.to_thread(self._get_file_record, file_id)
        object_response = await asyncio.to_thread(self._get_object_response, file_record["object_name"])

        disposition_type = "attachment" if as_attachment else "inline"
        filename = file_record["original_name"]
        disposition = f"{disposition_type}; filename*=UTF-8''{quote(filename)}"
        media_type = file_record.get("content_type") or "application/octet-stream"

        def stream_generator():
            try:
                for chunk in object_response.stream(32 * 1024):
                    yield chunk
            finally:
                object_response.close()
                object_response.release_conn()

        return StreamingResponse(
            stream_generator(),
            media_type=media_type,
            headers={
                "Content-Disposition": disposition,
                "X-File-Name": quote(filename),
            },
        )

    def _save_single_file(self, file: UploadFile, api_base_url: str) -> FileUploadResult:
        minio_client = None
        object_name = ""
        try:
            original_name = file.filename or ""
            if not original_name.strip():
                raise ValueError("文件名不能为空")

            extension = Path(original_name).suffix.lower()
            folder_name = self.SUPPORTED_EXTENSIONS.get(extension)
            if not folder_name:
                raise ValueError(f"不支持的文件类型: {extension or 'unknown'}")

            file_id = uuid4().hex
            object_name = self._build_object_name(folder_name, file_id, extension)
            file_size = self._get_file_size(file)
            content_type = self._get_content_type(file, extension)
            preview_url = self._build_api_file_url(api_base_url, "preview", file_id)
            download_url = self._build_api_file_url(api_base_url, "download", file_id)

            minio_client, put_result = self._execute_minio_operation(
                operation_name="put_object",
                operation=lambda client: (
                    client,
                    client.put_object(
                        bucket_name=self.BUCKET_NAME,
                        object_name=object_name,
                        data=file.file,
                        length=file_size,
                        content_type=content_type,
                    ),
                ),
            )

            file_info = {
                "file_id": file_id,
                "original_name": original_name,
                "file_name": f"{file_id}{extension}",
                "file_extension": extension.lstrip("."),
                "file_type": folder_name,
                "bucket_name": self.BUCKET_NAME,
                "folder_name": folder_name,
                "object_name": object_name,
                "storage_path": f"{self.BUCKET_NAME}/{object_name}",
                "storage_url": self._build_storage_url(object_name),
                "preview_url": preview_url,
                "download_url": download_url,
                "content_type": content_type,
                "file_size": file_size,
                "etag": getattr(put_result, "etag", ""),
            }

            self._insert_file_record(file_info)
            logger.info("File saved successfully: %s", file_info["storage_path"])
            return FileUploadResult(success=True, file_info=file_info)
        except Exception as exc:
            if minio_client and object_name:
                try:
                    self._execute_minio_operation(
                        operation_name="remove_object",
                        operation=lambda client: client.remove_object(self.BUCKET_NAME, object_name),
                    )
                except Exception as delete_exc:
                    logger.error("Cleanup uploaded file failed: %s", delete_exc, exc_info=True)
            logger.error("Save file failed: %s", exc, exc_info=True)
            return FileUploadResult(
                success=False,
                file_info={
                    "original_name": file.filename or "",
                    "error_message": str(exc),
                },
            )

    def _create_minio_client(self, secure: bool | None = None) -> Minio:
        return Minio(
            endpoint=self.minio_endpoint,
            access_key=self.minio_access_key,
            secret_key=self.minio_secret_key,
            secure=self.minio_secure if secure is None else secure,
        )

    def _get_mysql_connection(self):
        return pymysql.connect(
            host=self.mysql_host,
            port=self.mysql_port,
            user=self.mysql_user,
            password=self.mysql_password,
            database=self.DATABASE_NAME,
            charset="utf8mb4",
            autocommit=False,
            cursorclass=DictCursor,
            connect_timeout=10,
            read_timeout=30,
            write_timeout=30,
        )

    def _ensure_bucket_exists(self) -> None:
        if self.__class__._bucket_ready:
            return

        with self.__class__._bucket_lock:
            if self.__class__._bucket_ready:
                return

            def ensure_bucket(client: Minio) -> None:
                if not client.bucket_exists(self.BUCKET_NAME):
                    client.make_bucket(self.BUCKET_NAME)
                    logger.info("Created MinIO bucket: %s", self.BUCKET_NAME)

            self._execute_minio_operation(
                operation_name="ensure_bucket_exists",
                operation=ensure_bucket,
            )

            self.__class__._bucket_ready = True

    def _ensure_table_exists(self) -> None:
        if self.__class__._table_ready:
            return

        with self.__class__._table_lock:
            if self.__class__._table_ready:
                return

            create_table_sql = f"""
            CREATE TABLE IF NOT EXISTS `{self.TABLE_NAME}` (
                `id` BIGINT NOT NULL AUTO_INCREMENT,
                `file_id` VARCHAR(64) NOT NULL,
                `original_name` VARCHAR(255) NOT NULL,
                `file_name` VARCHAR(255) NOT NULL,
                `file_extension` VARCHAR(32) NOT NULL,
                `file_type` VARCHAR(32) NOT NULL,
                `bucket_name` VARCHAR(128) NOT NULL,
                `folder_name` VARCHAR(64) NOT NULL,
                `object_name` VARCHAR(512) NOT NULL,
                `storage_path` VARCHAR(1024) NOT NULL,
                `storage_url` VARCHAR(1024) DEFAULT NULL,
                `preview_url` VARCHAR(1024) DEFAULT NULL,
                `download_url` VARCHAR(1024) DEFAULT NULL,
                `content_type` VARCHAR(128) DEFAULT NULL,
                `file_size` BIGINT NOT NULL,
                `etag` VARCHAR(128) DEFAULT NULL,
                `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                PRIMARY KEY (`id`),
                UNIQUE KEY `uk_file_id` (`file_id`),
                KEY `idx_file_name` (`file_name`),
                KEY `idx_file_type` (`file_type`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """

            connection = self._get_mysql_connection()
            try:
                with connection.cursor() as cursor:
                    cursor.execute(create_table_sql)
                    self._ensure_column_exists(
                        cursor=cursor,
                        column_name="preview_url",
                        column_sql="ADD COLUMN `preview_url` VARCHAR(1024) DEFAULT NULL AFTER `storage_url`",
                    )
                    self._ensure_column_exists(
                        cursor=cursor,
                        column_name="download_url",
                        column_sql="ADD COLUMN `download_url` VARCHAR(1024) DEFAULT NULL AFTER `preview_url`",
                    )
                connection.commit()
                self.__class__._table_ready = True
                logger.info("MySQL table is ready: %s", self.TABLE_NAME)
            finally:
                connection.close()

    def _ensure_column_exists(self, cursor, column_name: str, column_sql: str) -> None:
        cursor.execute(
            """
            SELECT COUNT(1) AS column_count
            FROM information_schema.columns
            WHERE table_schema = %s
              AND table_name = %s
              AND column_name = %s
            """,
            (self.DATABASE_NAME, self.TABLE_NAME, column_name),
        )
        result = cursor.fetchone()
        if result and int(result.get("column_count", 0)) > 0:
            return

        cursor.execute(
            f"ALTER TABLE `{self.TABLE_NAME}` {column_sql}"
        )

    def _insert_file_record(self, file_info: Dict[str, Any]) -> None:
        insert_sql = f"""
        INSERT INTO `{self.TABLE_NAME}` (
            `file_id`,
            `original_name`,
            `file_name`,
            `file_extension`,
            `file_type`,
            `bucket_name`,
            `folder_name`,
            `object_name`,
            `storage_path`,
            `storage_url`,
            `preview_url`,
            `download_url`,
            `content_type`,
            `file_size`,
            `etag`
        ) VALUES (
            %(file_id)s,
            %(original_name)s,
            %(file_name)s,
            %(file_extension)s,
            %(file_type)s,
            %(bucket_name)s,
            %(folder_name)s,
            %(object_name)s,
            %(storage_path)s,
            %(storage_url)s,
            %(preview_url)s,
            %(download_url)s,
            %(content_type)s,
            %(file_size)s,
            %(etag)s
        )
        """

        connection = self._get_mysql_connection()
        try:
            with connection.cursor() as cursor:
                cursor.execute(insert_sql, file_info)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _build_object_name(self, folder_name: str, file_id: str, extension: str) -> str:
        return f"{folder_name}/{file_id}{extension}"

    def _build_storage_url(self, object_name: str) -> str:
        scheme = "https" if self.minio_secure else "http"
        return f"{scheme}://{self.minio_endpoint}/{self.BUCKET_NAME}/{object_name}"

    def _build_api_file_url(self, api_base_url: str, action: str, file_id: str) -> str:
        return f"{api_base_url}/api/v1/file/{action}/{file_id}"

    def _get_file_record(self, file_id: str) -> Dict[str, Any]:
        query_sql = f"""
        SELECT
            `file_id`,
            `original_name`,
            `file_name`,
            `file_extension`,
            `file_type`,
            `bucket_name`,
            `folder_name`,
            `object_name`,
            `storage_path`,
            `storage_url`,
            `preview_url`,
            `download_url`,
            `content_type`,
            `file_size`,
            `etag`
        FROM `{self.TABLE_NAME}`
        WHERE `file_id` = %s
        LIMIT 1
        """

        connection = self._get_mysql_connection()
        try:
            with connection.cursor() as cursor:
                cursor.execute(query_sql, (file_id,))
                result = cursor.fetchone()
                if not result:
                    raise ValueError("文件不存在")
                return result
        finally:
            connection.close()

    def _get_object_response(self, object_name: str):
        return self._execute_minio_operation(
            operation_name="get_object",
            operation=lambda client: client.get_object(self.BUCKET_NAME, object_name),
        )

    def _parse_minio_endpoint(self, endpoint: str, secure: bool) -> tuple[str, bool]:
        endpoint = (endpoint or "").strip()
        if not endpoint:
            raise ValueError("MINIO_ENDPOINT 不能为空")

        if "://" not in endpoint:
            return endpoint, secure

        parsed = urlsplit(endpoint)
        normalized_endpoint = parsed.netloc or parsed.path
        if not normalized_endpoint:
            raise ValueError("MINIO_ENDPOINT 配置无效")

        parsed_secure = parsed.scheme.lower() == "https"
        return normalized_endpoint, parsed_secure

    def _execute_minio_operation(self, operation_name: str, operation):
        secure_options = [self.minio_secure]
        if self.minio_secure:
            secure_options.append(False)

        last_exception = None
        for secure in secure_options:
            client = self._create_minio_client(secure=secure)
            try:
                result = operation(client)
                if self.minio_secure != secure:
                    logger.warning(
                        "MinIO connection switched to %s://%s for operation %s",
                        "https" if secure else "http",
                        self.minio_endpoint,
                        operation_name,
                    )
                    self.minio_secure = secure
                return result
            except Exception as exc:
                last_exception = exc
                if secure and self._is_ssl_error(exc):
                    logger.warning(
                        "MinIO HTTPS connection failed, retrying with HTTP. endpoint=%s, operation=%s, error=%s",
                        self.minio_endpoint,
                        operation_name,
                        exc,
                    )
                    continue
                raise

        raise last_exception

    def _is_ssl_error(self, exc: Exception) -> bool:
        error_message = str(exc).lower()
        ssl_keywords = [
            "ssl",
            "httpsconnectionpool",
            "wrong version number",
            "record layer failure",
            "tls",
        ]
        return any(keyword in error_message for keyword in ssl_keywords)

    def _get_file_size(self, file: UploadFile) -> int:
        file.file.seek(0, os.SEEK_END)
        file_size = file.file.tell()
        file.file.seek(0)
        return file_size

    def _get_content_type(self, file: UploadFile, extension: str) -> str:
        if file.content_type:
            return file.content_type

        guessed_type = self.CONTENT_TYPE_MAPPING.get(extension)
        if guessed_type:
            return guessed_type

        guessed_from_name, _ = mimetypes.guess_type(file.filename or "")
        return guessed_from_name or "application/octet-stream"
