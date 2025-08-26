# from mongoengine import Document, StringField
from mongoengine import Document, StringField, IntField, FloatField, ListField, DateTimeField, ObjectIdField, DictField

class WorkflowConfig(Document):
    id = ObjectIdField(primary_key=True)
    parent_id = ObjectIdField(max_value=20)
    viewport = DictField()
    name = StringField(max_length=255)
    description = StringField(max_length=500)
    nodes = ListField(max_length=255)
    edges = ListField(max_length=255)
    position = ListField(max_length=255)
    zoom = FloatField()
    created_by = StringField(max_length=255)
    created_time = DateTimeField()
    updated_by = StringField(max_length=255)
    updated_time = DateTimeField()
    version_no = IntField(required=False)

    meta = {'collection': 'workflow_config'}

    def __str__(self):
        return "id:{},name:{},description:{},parent_id:{},nodes:{},edges:{},position:{},zoom:{},viewport:{}".format(
            str(self.id), self.name, self.description, self.parent_id, self.nodes, self.edges, self.position, self.zoom,
            self.viewport)
        # return "_id:{}".format(
        #     self._id)

    def to_dict(self):
        # 定义一个方法将对象转换为字典
        return {
            'id': str(self.id),
            'name': self.name,
            'description': self.description if self.description is not None else '',
            'parent_id': str(self.parent_id) if self.parent_id else '',
            'nodes': self.nodes,
            "edges": self.edges,
            "position": self.position,
            "zoom": self.zoom,
            "viewport": self.viewport,
            "created_by": self.created_by,
            "created_time": self.created_time.isoformat() if self.created_time else '',  # datetime 转 ISO 字符串
            "updated_by": self.updated_by,
            "updated_time": self.created_time.isoformat() if self.created_time else '',  # datetime 转 ISO 字符串
            "version_no": self.version_no if self.version_no is not None else 0
        }

