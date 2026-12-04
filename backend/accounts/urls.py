from django.urls import path

from . import views

urlpatterns = [
    path("register/", views.register),
    path("sign-in/", views.sign_in),
    path("me/", views.me),
    path("me/name/", views.update_name),
    path("me/picture/", views.update_picture),
    # User Story 3.1: following other anglers
    path("anglers/", views.search_anglers),
    path("anglers/<str:username>/", views.angler),
    path("anglers/<str:username>/follow/", views.follow),
    path("anglers/<str:username>/unfollow/", views.unfollow),
]
