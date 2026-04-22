import logging
from typing import List

from fastapi import File, HTTPException, Request, UploadFile, status

from app.routers.base_router import BaseRouter
from app.schemas.common import ApiResponse
from app.services.save_file_service import SaveFileService

logger = logging.getLogger("SaveFileRouter")


class SaveFileRouter(BaseRouter):
    def __init__(self):
        logger.info("Initializing SaveFileRouter")
        super().__init__()
        self.router = self._register_routes()

    def _register_routes(self):
        self.router.post(
            "/data",
            response_model=ApiResponse,
            status_code=status.HTTP_200_OK,
            summary="文件批量上传",
            description="批量上传文件到 MinIO，并将文件信息同步写入 MySQL",
            tags=["文件管理"],
        )(self.upload_file)

        self.router.get(
            "/preview/{file_id}",
            summary="文件预览",
            description="根据 file_id 预览已上传文件",
            tags=["文件管理"],
        )(self.preview_file)

        self.router.get(
            "/download/{file_id}",
            summary="文件下载",
            description="根据 file_id 下载已上传文件",
            tags=["文件管理"],
        )(self.download_file)
        return self.router

    async def upload_file(
        self,
        request: Request,
        files: List[UploadFile] = File(
            ...,
            description="支持 doc、docx、json、excel、pdf、txt 格式的文件批量上传",
        ),
    ) -> ApiResponse:
        service = SaveFileService()
        try:
            result = await service.save_files(
                files=files,
                api_base_url=str(request.base_url).rstrip("/"),
            )

            if result["success_count"] == 0:
                return ApiResponse(
                    status=status.HTTP_400_BAD_REQUEST,
                    message="文件上传失败",
                    data=result,
                )

            message = "success"
            if result["failed_count"] > 0:
                message = "partial_success"

            return ApiResponse(
                status=status.HTTP_200_OK,
                message=message,
                data=result,
            )
        except ValueError as exc:
            logger.warning("File upload validation failed: %s", exc)
            return ApiResponse(
                status=status.HTTP_400_BAD_REQUEST,
                message=str(exc),
                data=None,
            )
        except Exception as exc:
            logger.error("File upload failed: %s", exc, exc_info=True)
            return ApiResponse(
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                message=f"文件上传失败: {str(exc)}",
                data=None,
            )

    async def preview_file(self, file_id: str):
        service = SaveFileService()
        try:
            response = await service.build_file_response(file_id=file_id, as_attachment=False)
            return response
        except ValueError as exc:
            logger.warning("Preview file failed: %s", exc)
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except Exception as exc:
            logger.error("Preview file failed: %s", exc, exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"文件预览失败: {str(exc)}",
            ) from exc

    async def download_file(self, file_id: str):
        service = SaveFileService()
        try:
            response = await service.build_file_response(file_id=file_id, as_attachment=True)
            return response
        except ValueError as exc:
            logger.warning("Download file failed: %s", exc)
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except Exception as exc:
            logger.error("Download file failed: %s", exc, exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"文件下载失败: {str(exc)}",
            ) from exc
