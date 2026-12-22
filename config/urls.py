from django.contrib import admin
from django.urls import path
from store import views
urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home),
    path('api/auth/signup/', views.api_signup),
    path('api/auth/login/', views.api_login),
    path('api/auth/logout/', views.api_logout),
    path('api/auth/me/', views.api_me),
    path('api/dashboard/', views.dashboard),
    path('api/products/<int:pk>/image/', views.upload_product_image),
    path('api/<str:module>/', views.api_list),
    path('api/<str:module>/<int:pk>/', views.api_detail),
]
