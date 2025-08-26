from mongoengine import Document, StringField, IntField, BooleanField, DateTimeField, ObjectIdField
import datetime


class TrainingFile(Document):
    id = ObjectIdField(primary_key=True)
    version_no = IntField(db_field='version_no')
    parent_id = ObjectIdField()  # 父目录ID
    is_directory = BooleanField(required=False, default=True)
    file_type = StringField(max_length=20)
    collection_name = StringField(max_length=100)  # 向量文档所属集合
    minio_path = StringField(max_length=1000)  # MinIO中的存储路径
    file_size = IntField(max_value=40241000)  # 文件大小(字节)
    file_extension = StringField(max_length=100)  # 文件扩展名
    file_name = StringField(max_length=255)  # 文件名
    description = StringField(max_length=255)
    status = StringField(max_length=20)
    created_time = DateTimeField()
    updated_time = DateTimeField()
    created_by = IntField(max_value=2)  # 上传者
    updated_by = IntField(max_value=2)  # 更新者

    meta = {'collection': 'training_files'}

    def __str__(self):
        return (
            "id:{}, parent_id:{}, is_directory:{}, file_type:{}, "
            "collection_name:{}, minio_path:{}, description:{}"
        ).format(
            str(self.id), self.parent_id, self.is_directory, self.file_type,
            self.collection_name, self.minio_path, self.description
        )

    def to_dict(self):
        return {
            'id': str(self.id),
            'parent_id': str(self.parent_id) if self.parent_id else None,
            'is_directory': self.is_directory,
            'file_type': self.file_type,
            'collection_name': self.collection_name,
            'minio_path': self.minio_path,
            'file_size': self.file_size,
            'file_extension': self.file_extension,
            'file_name': self.file_name,
            'description': self.description,
            'status': self.status,
            'created_time': str(self.created_time) if self.created_time else '',
            'updated_time': str(self.updated_time) if self.updated_time else '',
            'created_by': self.created_by,
            'updated_by': self.updated_by,
            'version_no': self.version_no if self.version_no is not None else 0
        }
