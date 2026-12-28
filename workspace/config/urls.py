"""RoomKit 根路由。"""
from django.urls import include, path

urlpatterns = [
    path("", include("bookings.urls")),
]
