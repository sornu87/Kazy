from django.urls import path
from . import views as v
urlpatterns=[
    path("auth/register",v.register),path("auth/login",v.login),path("auth/logout",v.logout),
    path("me",v.me),path("addresses",v.addresses),path("categories",v.categories),path("services",v.services),
    path("providers",v.providers),path("providers/<slug:pk>",v.provider_detail),path("me/availability",v.availability),
    path("quotes",v.quotes),path("bookings",v.bookings),path("bookings/<uuid:pk>",v.booking_detail),
    path("bookings/<uuid:pk>/messages",v.messages),path("bookings/<uuid:pk>/<slug:operation>",v.action),
]
