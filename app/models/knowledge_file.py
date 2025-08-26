from mongoengine import Document, StringField, IntField, DateTimeField, ObjectIdField


class KnowledgeFile(Document):
    id = ObjectIdField(primary_key=True)
    version_no = IntField(db_field='version_no')
    collection_name = StringField(max_length=256)  # 集合名称
    file_name = StringField(max_length=255)  # 文件名称
    file_type = StringField(max_length=20)
    minio_path = StringField(max_length=1000)  # MinIO中的存储路径
    chunk_strategy = StringField(max_length=20)
    description = StringField(max_length=255)
    status = StringField(max_length=20)
    created_time = DateTimeField()
    updated_time = DateTimeField()
    created_by = IntField(max_value=2)  # 上传者
    updated_by = IntField(max_value=2)  # 更新者

    meta = {'collection': 'knowledge_files'}

    def __str__(self):
        return (
            "id:{}, file_name:{}, file_type:{}, chunk_strategy:{}, "
            "description:{}, minio_path:{}, status:{}"
        ).format(
            str(self.id), self.file_name, self.file_type, self.chunk_strategy,
            self.description, self.minio_path, self.status
        )

    def to_dict(self):
        return {
            'id': str(self.id),
            'collection_name': self.collection_name,
            'file_name': self.file_name,
            'file_type': self.file_type,
            "minio_path": self.minio_path,
            "chunk_strategy": self.chunk_strategy,
            "description": self.description,
            "status": self.status,
            "created_time": str(self.created_time) if self.created_time else '',
            "updated_time": str(self.updated_time) if self.updated_time else '',
            "created_by": self.created_by,
            "updated_by": self.updated_by,
            "version_no": self.version_no if self.version_no is not None else 0,
        }
