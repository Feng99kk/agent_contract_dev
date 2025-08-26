from sqladmin import Admin, ModelView
from .models import User, Post

class UserAdmin(ModelView, model=User):
    column_list = [User.id, User.username, User.email]
    can_delete = False

class PostAdmin(ModelView, model=Post):
    column_list = [Post.id, Post.title, Post.author]

# 在 main.py 中挂载
admin = Admin(app, engine)
admin.add_view(UserAdmin)
admin.add_view(PostAdmin)