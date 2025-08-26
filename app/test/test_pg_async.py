import asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from urllib.parse import quote_plus

# 替换为你的实际参数
DB_USER = "PGRoot"
DB_PASSWORD = "Admin_202505"
DB_HOST = "10.10.10.18"
DB_PORT = 45432
DB_NAME = "bsk_dw"


async def main():
    encoded_password = quote_plus(DB_PASSWORD)
    # asyncpg使用timeout参数而非connect_timeout
    DATABASE_URL = f"postgresql+asyncpg://{DB_USER}:{encoded_password}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

    try:
        # 双重保险：同时使用asyncio的超时机制
        async with asyncio.timeout(100):
            engine = create_async_engine(DATABASE_URL, echo=True)
            async with engine.connect() as conn:
                result = await conn.execute(text("SELECT 1"))
                print("连接成功！结果:", result.scalar())
    except Exception as e:
        print("连接失败:", str(e))


asyncio.run(main())