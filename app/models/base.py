# app/models/base.py
from app.database import Base

# 基础模型类
class BaseModel(Base):
    __abstract__ = True
    # 公共字段可以在这里定义