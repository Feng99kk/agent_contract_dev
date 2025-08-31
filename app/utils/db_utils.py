import os
from pymongo import MongoClient
from dotenv import load_dotenv
from app.config import settings
# 加载环境变量
# load_dotenv()

# 全局客户端和数据库实例
# client = get_mongo_client()
# db = client[os.getenv("MONGODB_DB_NAME", "tws")]

#client = MongoClient('mongodb://xiaorui:Fy123456@114.217.53.234:27017/fastgpt?authSource=admin&directConnection=true')
mongo_db_host = settings.MONGO_DB_HOST
mongo_db_port = settings.MONGO_DB_PORT
mongo_db_name = settings.MONGO_DB_NAME
mongo_db_user = settings.MONGO_DB_USER
mongo_db_password = settings.MONGO_DB_PASSWORD
client = MongoClient(f'mongodb://{mongo_db_user}:{mongo_db_password}@{mongo_db_host}:{mongo_db_port}/{mongo_db_name}?authSource=admin&directConnection=true')
# client = MongoClient(f'mongodb://{mongo_db_host}:{mongo_db_port}/{mongo_db_name}?authSource=admin&directConnection=true')
# 选择或创建数据库和集合
# 选择或创建数据库和集合
db = client[mongo_db_name]

def get_current_collection(collection_name):
  collection = db[collection_name]
  return collection


def paginate_query(collection_name, ui_page, query={}):
  """
  对MongoDB中的集合进行分页查询。

  :param collection_name: MongoDB集合名
  :param page_number: 页码（从1开始）
  :param page_size: 每页大小
  :param query: 查询条件
  :return: 查询结果列表
  """
  if isinstance(ui_page, dict) and not ui_page:
    page_num = 1
    page_size  = 10000
    ui_page["pageNum"] = page_num
    ui_page["pageSize"] = page_size
  else :
    page_num=int(ui_page.get("pageNum"))
    page_size=int(ui_page.get("pageSize"))
  skip = (page_num - 1) * page_size
  collection = db[collection_name]
  # 先查询总条数
  total_count = collection.count_documents(query)
  documents = collection.find(query).skip(skip).limit(page_size)
  ui_page["total"] = total_count
  num_pages = total_count // page_size
  if total_count % page_size > 0 :
    num_pages = num_pages + 1
  ui_page["num_pages"] = num_pages
  return list(documents),ui_page

def to_dict(obj):
  if obj.get("_id") is not None:
    obj["_id"] = str(obj.get("_id"))
  if obj.get("parent_id") is not None:
    obj["parent_id"] = str(obj.get("parent_id"))
  if obj.get("teamId") is not None:
    obj["teamId"] = str(obj.get("teamId"))
  if obj.get("tmbId") is not None:
    obj["tmbId"] = str(obj.get("tmbId"))
  if obj.get("chatConfig") is not None:
    obj["chatConfig"] = str(obj.get("chatConfig"))

  return obj

#动态构建对象
def build_model(model_obj, base_model_dict):
  for key in base_model_dict.keys():
    if key == "version_no" :
      setattr(model_obj, key, base_model_dict[key] + 1)
    else:
      setattr(model_obj, key, base_model_dict[key])

# 初始化MongoDB连接
def get_mongo_client():
    """获取MongoDB客户端实例"""
    return MongoClient(settings.MONGO_URI)


def close_mongo_connection():
    """关闭MongoDB连接"""
    if client:
        client.close()
