from mongoengine import Document, StringField, IntField, FloatField, ListField, DateTimeField, ObjectIdField, DictField
from bson import ObjectId


class ChatFlowConfig(Document):
    id = ObjectIdField(primary_key=True, default=ObjectId)
    version_no = IntField(db_field='version_no', default=0)
    viewport = DictField()
    name = StringField(max_length=255, required=True)
    description = StringField(max_length=500)
    nodes = ListField(default=[])
    edges = ListField(default=[])
    position = ListField(default=[])
    zoom = FloatField()
    created_by = StringField(max_length=255)
    created_time = DateTimeField()
    updated_by = StringField(max_length=255)
    updated_time = DateTimeField()

    meta = {'collection': 'chat_flow_config'}

    def __str__(self):
        return (
            "id:{}, name:{}, description:{}, nodes:{}, edges:{}, "
            "position:{}, zoom:{}, viewport:{}"
        ).format(
            str(self.id), self.name, self.description, self.nodes,
            self.edges, self.position, self.zoom, self.viewport
        )

    def to_dict(self):
        return {
            'id': str(self.id),
            'name': self.name,
            'description': self.description,
            'nodes': self.nodes,
            "edges": self.edges,
            "position": self.position,
            "zoom": self.zoom,
            "viewport": self.viewport,
            "created_by": self.created_by,
            "created_time": str(self.created_time) if self.created_time else None,
            "updated_by": self.updated_by,
            "updated_time": str(self.updated_time) if self.updated_time else None,
            "version_no": self.version_no
        }
