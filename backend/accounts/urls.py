from django.urls import path

from . import views

urlpatterns = [
    path("register/", views.register),
    path("sign-in/", views.sign_in),
    path("me/", views.me),
    path("me/name/", views.update_name),
    path("me/picture/", views.update_picture),
    # User Stories 3.1 and 3.2: following other anglers
    path("me/privacy/", views.update_privacy),
    path("me/follow-requests/", views.follow_requests),
    path("me/follow-requests/<str:username>/approve/", views.approve_follow_request),
    path("me/follow-requests/<str:username>/decline/", views.decline_follow_request),
    path("anglers/", views.search_anglers),
    path("anglers/<str:username>/", views.angler),
    path("anglers/<str:username>/follow/", views.follow),
    path("anglers/<str:username>/unfollow/", views.unfollow),
]
