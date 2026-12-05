from django.urls import path
from . import views, passkey_views

urlpatterns = [
    path("me/auth-settings/passkeys/register/options/", passkey_views.passkey_register_options),
    path("me/auth-settings/passkeys/register/verify/", passkey_views.passkey_register_verify),
    path("me/auth-settings/passkeys/authenticate/options/", passkey_views.passkey_auth_options),
    path("me/auth-settings/passkeys/authenticate/verify/", passkey_views.passkey_auth_verify),
    path("me/auth-settings/passkeys/", passkey_views.passkey_list),
    path("register/", views.register),
    path("sign-in/", views.sign_in),
    path("sign-out/", views.sign_out),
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

from . import step_up_views
urlpatterns += [
    path("me/step-up/start/", step_up_views.start),
    path("me/step-up/email/request/", step_up_views.email_request),
    path("me/step-up/email/verify/", step_up_views.email_verify),
    path("me/step-up/authenticator/verify/", step_up_views.totp_verify),
    path("me/step-up/passkey/options/", step_up_views.passkey_options),
    path("me/step-up/passkey/verify/", step_up_views.passkey_verify),
    path("me/step-up/authorize/", step_up_views.authorize),
    path("me/step-up/cancel/", step_up_views.cancel),
]

urlpatterns += [path("me/auth-settings/remove/", views.remove_authentication_factor)]


from . import sensitive_views
urlpatterns += [
    path('me/sensitive/username/', sensitive_views.username),
    path('me/sensitive/password/', sensitive_views.password),
    path('me/sensitive/email/request/', sensitive_views.email_request),
    path('me/sensitive/email/verify/', sensitive_views.email_verify),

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

urlpatterns += [path('me/sensitive/delete/', sensitive_views.delete_account)]

from . import catch_views
urlpatterns += [
    path("me/catches/", catch_views.own),
    path("me/following/catches/", catch_views.timeline),
    path("anglers/<str:username>/catches/", catch_views.angler_catches),
    path("anglers/<str:username>/compare/", catch_views.compare),
]
