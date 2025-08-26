from mongoengine import Document, StringField, IntField, DateTimeField, ObjectIdField, ReferenceField, DictField
from datetime import datetime
from .knowledge_file import KnowledgeFile  # 假设KnowledgeFile在同一个包中
from hashlib import sha256


class Chunk(Document):
    """文件分块文档模型，用于存储文件内容的分块信息"""
    id = ObjectIdField(primary_key=True, db_field="id")
    version_no = IntField(db_field='version_no', default=0)  # 版本号，替换原__v

    # 关联的源文件信息
    file_id = ObjectIdField(required=True)  # 源文件ID
    chunk_id = StringField(max_length=100)

    # 分块内容相关信息
    chunk_content = StringField(max_length=2000)  # 分块的实际内容
    chunk_index = IntField(required=True)  # 分块序号，用于重组文件
    chunk_size = IntField()  # 分块大小（字节）
    chunk_hash = StringField(max_length=100)  # 分块内容的哈希值，用于校验
    chunk_type = StringField(max_length=20, default="text")  # 分块类型: text, binary, table等

    # 分块状态
    status = StringField(max_length=20, default="created", choices=[
        "created", "processing", "indexed", "error"
    ])  # 状态选项

    # 时间戳
    created_time = DateTimeField(default=datetime.utcnow)
    updated_time = DateTimeField(default=datetime.utcnow)

    # 操作人信息
    created_by = IntField()  # 创建者ID
    updated_by = IntField()  # 更新者ID

    # 元数据字段
    metadata = DictField()  # 存储额外元数据
    vector_id = StringField(max_length=100)  # 关联的向量ID

    # 存储到mongodb的集合名称
    meta = {
        'collection': 'chunks'
    }

    def __str__(self):
        return (
            f"Chunk(id={str(self.id)}, file_id={str(self.file_id)}, "
            f"index={self.chunk_index}, status={self.status})"
        )

    def save(self, *args, **kwargs):
        """重写save方法，自动更新时间和哈希值"""
        self.updated_time = datetime.utcnow()

        # 自动生成内容哈希
        if self.chunk_content:
            self.chunk_hash = self.calculate_hash()

        # 自动计算分块大小
        if not self.chunk_size and self.chunk_content:
            self.chunk_size = len(self.chunk_content.encode('utf-8'))

        return super().save(*args, **kwargs)

    def calculate_hash(self):
        """计算分块内容的哈希值"""
        return sha256(self.chunk_content.encode('utf-8')).hexdigest()

    def to_dict(self):
        """将文档转换为字典格式"""
        return {
            'id': str(self.id),
            'file_id': str(self.file_id),
            'chunk_id': str(self.chunk_id),
            'chunk_content': self.chunk_content,
            'chunk_index': self.chunk_index,
            'chunk_size': self.chunk_size,
            'chunk_hash': self.chunk_hash,
            'chunk_type': self.chunk_type,
            'status': self.status,
            'created_time': self.created_time.isoformat() if self.created_time else None,
            'updated_time': self.updated_time.isoformat() if self.updated_time else None,
            'created_by': self.created_by,
            'updated_by': self.updated_by,
            'metadata': self.metadata,
            'vector_id': self.vector_id,
            'version_no': self.version_no,
        }

    @classmethod
    def create_from_text(cls, knowledge_file, text, index,** kwargs):
        """从文本内容创建分块"""
        return cls(
            file_id=knowledge_file.id,
            chunk_content=text,
            chunk_index=index,
            **kwargs
        ).save()

    @classmethod
    def get_by_file(cls, file_id, status=None):
        """获取指定文件的所有分块"""
        query = {'file_id': file_id}
        if status:
            query['status'] = status
        return cls.objects(** query).order_by('chunk_index')

    @classmethod
    def get_by_hash(cls, content_hash):
        """通过内容哈希查找分块"""
        return cls.objects(chunk_hash=content_hash).first()

    def update_content(self, new_content, updated_by=None):
        """更新分块内容"""
        self.chunk_content = new_content
        if updated_by:
            self.updated_by = updated_by
        self.save()
        return self

    def mark_as_indexed(self, vector_id):
        """标记分块为已索引状态"""
        self.status = "indexed"
        self.vector_id = vector_id
        self.save()

    def mark_as_error(self, error_message):
        """标记分块处理错误"""
        self.status = "error"
        if not self.metadata:
            self.metadata = {}
        self.metadata['error'] = error_message
        self.save()
