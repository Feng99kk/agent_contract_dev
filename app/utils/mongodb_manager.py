from pymongo import MongoClient, ASCENDING
from pymongo.errors import DuplicateKeyError, OperationFailure
import hashlib
from datetime import datetime
import os


class MongoDBChunkManager:
    def __init__(self):
        # 从环境变量获取配置
        mongo_uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
        db_name = os.getenv("MONGO_DB_NAME", "tws")

        self.client = MongoClient(mongo_uri)
        self.db = self.client[db_name]
        self.chunks_col = self.db["chunks"]
        self._create_indexes()

    def _create_indexes(self):
        """创建必要的数据库索引"""
        indexes = [
            [("file_id", ASCENDING), ("chunk_index", ASCENDING)],
            [("chunk_hash", ASCENDING)],
            [("chunk_type", ASCENDING)]
        ]

        for index_fields in indexes:
            try:
                self.chunks_col.create_index(index_fields)
            except OperationFailure as e:
                print(f"索引创建失败: {e}")

    def create_text_chunk(self, file_id, chunk_index, text):
        """创建文本分片"""
        chunk_id = f"{file_id}_{chunk_index}"
        content_hash = hashlib.sha256(text.encode('utf-8')).hexdigest()

        chunk_doc = {
            "_id": chunk_id,
            "file_id": file_id,
            "chunk_index": chunk_index,
            "chunk_type": "text",
            "chunk_content": text,
            "chunk_hash": content_hash,
            "created_time": datetime.utcnow(),
            "updated_time": datetime.utcnow()
        }

        try:
            self.chunks_col.save(chunk_doc)
            return chunk_id
        except DuplicateKeyError:
            # 分片已存在，更新内容
            return self.update_text_chunk(chunk_id, text)

    def update_text_chunk(self, chunk_id, new_text):
        """更新文本分片"""
        new_hash = hashlib.sha256(new_text.encode('utf-8')).hexdigest()

        result = self.chunks_col.update_one(
            {"_id": chunk_id},
            {"$set": {
                "text": new_text,
                "chunk_hash": new_hash,
                "updated_time": datetime.utcnow()
            }}
        )

        if result.modified_count == 0:
            raise ValueError(f"分片 {chunk_id} 更新失败")
        return chunk_id

    def get_chunk(self, chunk_id):
        """获取单个分片"""
        return self.chunks_col.find_one({"_id": chunk_id})

    def delete_chunk(self, chunk_id):
        """删除单个分片"""
        result = self.chunks_col.delete_one({"_id": chunk_id})
        if result.deleted_count == 0:
            raise ValueError(f"分片 {chunk_id} 不存在")

    def get_file_chunks(self, file_id):
        """获取文件的所有分片"""
        return list(self.chunks_col.find({"file_id": file_id}).sort("chunk_index", ASCENDING))