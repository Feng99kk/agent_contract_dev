from datetime import timedelta

from app.schemas.common import ApiResponse
from app.utils.minio_client import MinioClient
import logging
import uuid
import re
import os

logger = logging.getLogger(__name__)
minio_client = MinioClient()

class UploadFile:
    def __init__(self):
        logger.info("Uploading file")

    def upload_file(self,request,bucket_name):
        """处理Apifox上传的文件并保存到MinIO"""
        # 验证请求方法和文件
        if 'file' not in request.FILES:
            return ApiResponse(
                status=400,
                message= '未提供文件'
            )

        uploaded_file = request.FILES['file']

        try:
            # 1. 净化文件名（防止路径注入和特殊字符）
            safe_filename = re.sub(r'[^\w\-.]', '_', uploaded_file.name)

            # 2. 生成唯一文件名（避免冲突）
            file_base, file_ext = os.path.splitext(safe_filename)
            unique_suffix = uuid.uuid4().hex[:8]
            minio_filename = f"{file_base}_{unique_suffix}{file_ext}"
            logger.info(f"file_base,file_ext,minio_filename,{file_base,file_ext,minio_filename},unique_suffix:{unique_suffix}")
            # 3. 上传到MinIO
            stored_name = minio_client.upload_file_for_bucket(
                file_object=uploaded_file,
                original_name=safe_filename,
                bucket_name=bucket_name,
                minio_object_name=minio_filename
            )

            # 4. 生成访问URL（有效期7天）
            file_url = minio_client.get_presigned_url(
                object_name=stored_name,
                expires_in=timedelta(7)
            )

            # 5. 返回结果
            return {
                'original_filename': uploaded_file.name,
                'stored_filename': stored_name,
                'file_url': file_url,
                'file_size': uploaded_file.size,
                'content_type': uploaded_file.content_type or 'application/octet-stream'
            }

        except Exception as e:
            logger.error(f"文件上传失败: {str(e)}", exc_info=True)
            return None

    def download_file(self,bucket_name,object_name):
        try:
            # 从MinIO获取文件流
            response = minio_client.get_object_bucket(bucket_name,object_name)
            content_bytes = response.read()
            response.close()
            response.release_conn()
            # 将字节流解码为字符串
            content = content_bytes.decode('utf-8')
            return content
        except Exception as e:
            logger.error(f"下载文件失败: {str(e)}", exc_info=True)
            return None