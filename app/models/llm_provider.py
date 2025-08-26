from mongoengine import Document, StringField, IntField, BooleanField, DateTimeField, ObjectIdField


class LLMProvider(Document):
    id = ObjectIdField(primary_key=True)
    version_no = IntField(db_field='version_no')
    model_name = StringField(max_length=100)  # 模型名称
    model_type = StringField(max_length=100)  # 模型类型 文本\向量
    provider_type = StringField(max_length=100)  # 提供者类型
    api_key = StringField(max_length=255,required=False)  # API密钥
    base_url = StringField(max_length=255)  # 模型地址
    token_number = IntField(default=40000000)  # 令牌数量
    is_default = BooleanField(default=False)  # 是否为默认模型
    created_time = DateTimeField()  # 创建时间
    updated_time = DateTimeField()  # 更新时间
    created_by = IntField(max_value=2)  # 创建者
    updated_by = IntField(max_value=2)  # 更新者

    meta = {'collection': 'llm_providers'}

    def __str__(self):
        return (
            "id:{}, model_name:{}, provider_type:{}, api_key:{}, "
            "base_url:{}, token_number:{}, is_default:{}"
        ).format(
            str(self.id), self.model_name, self.provider_type, self.api_key,
            self.base_url, self.token_number, self.is_default
        )

    def to_dict(self):
        return {
            'id': str(self.id),
            'model_name': self.model_name,
            'model_type': self.model_type,
            'provider_type': self.provider_type,
            "api_key": self.api_key,
            "base_url": self.base_url,
            "token_number": self.token_number,
            "is_default": self.is_default,
            "created_time": str(self.created_time) if self.created_time else '',
            "updated_time": str(self.updated_time) if self.updated_time else '',
            "created_by": self.created_by,
            "updated_by": self.updated_by,
            "version_no": self.version_no if self.version_no is not None else 0,
        }
