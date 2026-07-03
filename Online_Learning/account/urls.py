from django.urls import path
from . import views
from django.contrib.auth import views as auth_views

urlpatterns = [
    # 使用 Django 内置登录视图
    path('login/', auth_views.LoginView.as_view(), name='login'),
    # 使用自定义注册视图（带表单验证）
    path('register/', views.register, name='register'),
    # 自定义登出视图
    path('logout/', views.user_logout, name='logout'),
]
