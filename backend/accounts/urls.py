from django.urls import path
from . import views

urlpatterns = [
    path("register/", views.register),
    path("sign-in/", views.sign_in),
    path("me/", views.me),
    path("me/name/", views.update_name),

    # Feature 1.5: Authentication Settings
    path(
        "me/auth-settings/trust-level/",
        views.update_authentication_trust_level,
        name="update_authentication_trust_level",
    ),

    path(
        "me/auth-settings/",
        views.get_authentication_settings,
        name="get_authentication_settings",
    ),

    path(
    "me/auth-settings/email/request/",
    views.request_email_verification,
    name="request_email_verification",
    ),

    path(
    "me/auth-settings/email/verify/",
    views.verify_email_verification,
    name="verify_email_verification",   
    ),

    path(
    "me/auth-settings/authenticator/start/",
    views.start_authenticator_enrollment,
    name="start_authenticator_enrollment",
    ),


    path(
    "me/auth-settings/authenticator/verify/",
    views.verify_authenticator_enrollment,
    name="verify_authenticator_enrollment",
    ),


]