# app/error_handlers.py
from fastapi import Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from pymongo.errors import PyMongoError
from .exceptions import BaseAPIException

# app/error_handlers.py (更新部分)
from .logger import logger

async def sqlalchemy_error_handler(request: Request, exc: SQLAlchemyError):
    """SQLAlchemy 异常处理器"""
    logger.error(f"SQLAlchemy error: {str(exc)}", exc_info=True)
    return JSONResponse(...)

async def pymongo_error_handler(request: Request, exc: PyMongoError):
    """PyMongo 异常处理器"""
    logger.error(f"MongoDB error: {str(exc)}", exc_info=True)
    return JSONResponse(...)

async def unhandled_exception_handler(request: Request, exc: Exception):
    """未处理异常处理器"""
    logger.critical(f"Unhandled exception: {str(exc)}", exc_info=True)
    return JSONResponse(...)
async def base_api_exception_handler(request: Request, exc: BaseAPIException):
    """基础 API 异常处理器"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.status_code,
                "message": exc.detail,
                "type": exc.__class__.__name__
            }
        },
        headers=exc.headers
    )


async def sqlalchemy_error_handler(request: Request, exc: SQLAlchemyError):
    """SQLAlchemy 异常处理器"""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": status.HTTP_500_INTERNAL_SERVER_ERROR,
                "message": "Database operation failed",
                "type": "DatabaseException",
                "detail": str(exc)
            }
        }
    )


async def pymongo_error_handler(request: Request, exc: PyMongoError):
    """PyMongo 异常处理器"""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": status.HTTP_500_INTERNAL_SERVER_ERROR,
                "message": "MongoDB operation failed",
                "type": "MongoOperationException",
                "detail": str(exc)
            }
        }
    )


async def validation_exception_handler(request: Request, exc: Exception):
    """通用验证异常处理器"""
    # 这里可以处理 Pydantic 验证异常或其他验证错误
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "error": {
                "code": status.HTTP_400_BAD_REQUEST,
                "message": "Validation error",
                "type": "ValidationException",
                "detail": str(exc)
            }
        }
    )


async def unhandled_exception_handler(request: Request, exc: Exception):
    """未处理异常处理器"""
    # 在实际应用中，这里应该记录详细的错误日志
    import traceback
    traceback.print_exc()

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": status.HTTP_500_INTERNAL_SERVER_ERROR,
                "message": "Internal server error",
                "type": "InternalServerError",
                "detail": "An unexpected error occurred"
            }
        }
    )


def register_exception_handlers(app):
    """注册所有异常处理器到 FastAPI 应用"""
    # 注册自定义异常处理器
    app.add_exception_handler(BaseAPIException, base_api_exception_handler)

    # 注册数据库异常处理器
    app.add_exception_handler(SQLAlchemyError, sqlalchemy_error_handler)
    app.add_exception_handler(PyMongoError, pymongo_error_handler)

    # 注册其他通用异常处理器
    app.add_exception_handler(ValueError, validation_exception_handler)
    app.add_exception_handler(TypeError, validation_exception_handler)

    # 注册未处理异常处理器（最后注册）
    app.add_exception_handler(Exception, unhandled_exception_handler)