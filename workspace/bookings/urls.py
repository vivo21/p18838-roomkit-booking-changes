"""RoomKit v2 路由（替代正确实现）。"""
from django.urls import path

from . import views

urlpatterns = [
    path("api/rooms/", views.rooms_list, name="rooms-list"),
    path("api/bookings/", views.bookings_collection, name="bookings-collection"),
    path(
        "api/bookings/<int:booking_id>/cancel/",
        views.booking_cancel,
        name="booking-cancel",
    ),
    path("api/waitlist/", views.waitlist_collection, name="waitlist-collection"),
    path(
        "api/waitlist/<int:waitlist_id>/cancel/",
        views.waitlist_cancel,
        name="waitlist-cancel",
    ),
    path(
        "api/reports/utilization/",
        views.report_utilization,
        name="report-utilization",
    ),
]
