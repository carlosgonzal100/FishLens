# Backend tests for the acceptance criteria in spec.md that the accounts API handles.
# Each test sends a request to the real endpoint and checks the response and the database.
# Django creates a temporary test database and deletes it afterward.
import base64
import json

from django.test import TestCase

from .models import Account, Follow

REGISTER_URL = "/api/accounts/register/"
SIGN_IN_URL = "/api/accounts/sign-in/"
ME_URL = "/api/accounts/me/"
NAME_URL = "/api/accounts/me/name/"
PICTURE_URL = "/api/accounts/me/picture/"
PRIVACY_URL = "/api/accounts/me/privacy/"
REQUESTS_URL = "/api/accounts/me/follow-requests/"
SEARCH_URL = "/api/accounts/anglers/"

VALID_ACCOUNT = {
    "firstName": "Alex",
    "lastName": "Rivera",
    "email": "angler@example.com",
    "username": "fishfan2024",
    "password": "Fish!2024",
}


class AccountsTestCase(TestCase):
    def post(self, url, body):
        return self.client.post(url, data=json.dumps(body), content_type="application/json")

    def register(self, **changes):
        return self.post(REGISTER_URL, {**VALID_ACCOUNT, **changes})

    def assert_rejected(self, response, field, requirement):
        self.assertEqual(response.status_code, 400)
        self.assertIn(requirement, response.json()["errors"][field])
        self.assertEqual(Account.objects.count(), 0)


class RegisterTests(AccountsTestCase):
    """User Story 1.2 - Register an Account"""

    def test_ac1_valid_unused_details_create_the_account(self):
        response = self.register()

        self.assertEqual(response.status_code, 201)
        account = Account.objects.get()
        self.assertEqual(account.first_name, "Alex")
        self.assertEqual(account.last_name, "Rivera")
        self.assertEqual(account.email, "angler@example.com")
        self.assertEqual(account.username, "fishfan2024")

    def test_ac2_a_missing_field_is_rejected_and_creates_no_account(self):
        for field in VALID_ACCOUNT:
            with self.subTest(field=field):
                response = self.register(**{field: ""})
                self.assert_rejected(response, "form", "required")

    def test_ac3_an_invalid_name_is_rejected_and_creates_no_account(self):
        for name in ["Al", "A" * 21, "Carl0s", "Car!os"]:
            with self.subTest(name=name):
                self.assert_rejected(self.register(firstName=name), "firstName", "3 to 20 letters")
                self.assert_rejected(self.register(lastName=name), "lastName", "3 to 20 letters")

        # The limits themselves (3 and 20 letters) are allowed.
        response = self.register(firstName="Abe", lastName="A" * 20)
        self.assertEqual(response.status_code, 201)

    def test_ac4_an_invalid_email_is_rejected_and_creates_no_account(self):
        for email in ["angler", "angler@", "angler@example", "@example.com"]:
            with self.subTest(email=email):
                self.assert_rejected(self.register(email=email), "email", "valid format")

    def test_ac5_a_username_outside_8_to_16_characters_is_rejected(self):
        for username in ["a" * 7, "a" * 17]:
            with self.subTest(username=username):
                self.assert_rejected(self.register(username=username), "username", "between 8 and 16")

        # The limits themselves (8 and 16 characters) are allowed.
        self.assertEqual(self.register(username="a" * 8).status_code, 201)
        response = self.register(username="b" * 16, email="second@example.com")
        self.assertEqual(response.status_code, 201)

    def test_ac6_an_invalid_password_is_rejected_and_creates_no_account(self):
        invalid_passwords = [
            "Fish!12",  # only 7 characters
            "12345!678",  # no letter
            "Fishing!!",  # no number
            "Fishing12",  # no special character
        ]
        for password in invalid_passwords:
            with self.subTest(password=password):
                self.assert_rejected(self.register(password=password), "password", "at least 8 characters")

        # The limit itself (exactly 8 characters) is allowed.
        self.assertEqual(self.register(password="Fish!123").status_code, 201)

    def test_ac7_a_username_or_email_already_in_use_is_rejected(self):
        self.register()

        # Same username, different email. Capital letters must not get around the check.
        response = self.register(email="other@example.com", username="FISHFAN2024")
        self.assertEqual(response.status_code, 409)
        self.assertIn("already in use", response.json()["errors"]["form"])
        self.assertEqual(Account.objects.count(), 1)

        # Same email, different username.
        response = self.register(email="ANGLER@EXAMPLE.COM", username="otherangler")
        self.assertEqual(response.status_code, 409)
        self.assertIn("already in use", response.json()["errors"]["form"])
        self.assertEqual(Account.objects.count(), 1)


class SignInTests(AccountsTestCase):
    """User Story 1.3 - Sign In"""

    def setUp(self):
        self.register()

    def test_ac1_the_correct_username_and_password_sign_the_user_in(self):
        response = self.post(SIGN_IN_URL, {"username": "fishfan2024", "password": "Fish!2024"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["account"]["username"], "fishfan2024")

    def test_ac2_a_wrong_username_or_password_shows_the_exact_message_and_allows_retry(self):
        attempts = [
            {"username": "fishfan2024", "password": "Wrong!2024"},
            {"username": "notauser2024", "password": "Fish!2024"},
        ]
        for attempt in attempts:
            with self.subTest(attempt=attempt):
                response = self.post(SIGN_IN_URL, attempt)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.json()["errors"]["form"], "Incorrect username or password")

        # Trying again with the correct details works.
        response = self.post(SIGN_IN_URL, {"username": "fishfan2024", "password": "Fish!2024"})
        self.assertEqual(response.status_code, 200)


class ProfileTests(AccountsTestCase):
    """User Story 2.1 - View Profile"""

    def test_ac1_a_signed_in_user_gets_their_own_details_and_no_one_else_does(self):
        self.register()
        token = self.post(SIGN_IN_URL, {"username": "fishfan2024", "password": "Fish!2024"}).json()["token"]

        response = self.client.get(ME_URL, headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(response.status_code, 200)
        account = response.json()["account"]
        self.assertEqual(account["firstName"], "Alex")
        self.assertEqual(account["lastName"], "Rivera")
        self.assertEqual(account["username"], "fishfan2024")
        self.assertNotIn("password", account)

        for headers in [{}, {"Authorization": "Bearer fishfan2024"}, {"Authorization": f"Bearer {token}x"}]:
            with self.subTest(headers=headers):
                self.assertEqual(self.client.get(ME_URL, headers=headers).status_code, 401)


class EditProfileTests(AccountsTestCase):
    """User Story 2.3 - Edit Profile Information"""

    def sign_in(self, username="fishfan2024", password="Fish!2024"):
        return self.post(SIGN_IN_URL, {"username": username, "password": password}).json()["token"]

    def update_name(self, token, first_name, last_name):
        return self.client.post(
            NAME_URL,
            data=json.dumps({"firstName": first_name, "lastName": last_name}),
            content_type="application/json",
            headers={"Authorization": f"Bearer {token}"},
        )

    def test_ac1_a_valid_name_is_saved(self):
        self.register()
        response = self.update_name(self.sign_in(), "Alexander", "Dana")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["account"]["firstName"], "Alexander")
        account = Account.objects.get()
        self.assertEqual(account.first_name, "Alexander")
        self.assertEqual(account.last_name, "Dana")

    def test_ac2_an_invalid_name_is_not_saved_and_the_rule_is_shown(self):
        self.register()
        token = self.sign_in()
        for name in ["", "Al", "A" * 21, "Carl0s", "Car!os"]:
            with self.subTest(name=name):
                response = self.update_name(token, name, "Rivera")
                self.assertEqual(response.status_code, 400)
                self.assertIn("3 to 20 letters", response.json()["errors"]["firstName"])

                response = self.update_name(token, "Alex", name)
                self.assertEqual(response.status_code, 400)
                self.assertIn("3 to 20 letters", response.json()["errors"]["lastName"])

        account = Account.objects.get()
        self.assertEqual(account.first_name, "Alex")
        self.assertEqual(account.last_name, "Rivera")

    def test_a_name_can_only_be_changed_by_someone_signed_in(self):
        self.register()
        token = self.sign_in()
        for bad_token in ["", "fishfan2024", f"{token}x"]:
            with self.subTest(token=bad_token):
                self.assertEqual(self.update_name(bad_token, "Alexander", "Dana").status_code, 401)
        self.assertEqual(Account.objects.get().first_name, "Alex")

    def test_a_user_can_only_change_their_own_name(self):
        self.register()
        self.register(email="other@example.com", username="otherangler", firstName="Jordan")
        self.update_name(self.sign_in(), "Alexander", "Dana")

        other = Account.objects.get(username="otherangler")
        self.assertEqual(other.first_name, "Jordan")
        self.assertEqual(other.last_name, "Rivera")


# A tiny file that starts like a real JPEG, written as the app sends it.
JPEG = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff\xe0" + b"0" * 100).decode()


class ProfilePictureTests(AccountsTestCase):
    """User Story 2.2 - Manage Profile Picture"""

    def sign_in(self, username="fishfan2024", password="Fish!2024"):
        return self.post(SIGN_IN_URL, {"username": username, "password": password}).json()["token"]

    def update_picture(self, token, picture):
        return self.client.post(
            PICTURE_URL,
            data=json.dumps({"picture": picture}),
            content_type="application/json",
            headers={"Authorization": f"Bearer {token}"},
        )

    def test_ac3_a_new_picture_is_saved_and_shown_on_the_profile(self):
        self.register()
        token = self.sign_in()

        response = self.update_picture(token, JPEG)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Account.objects.get().profile_picture, JPEG)
        me = self.client.get(ME_URL, headers={"Authorization": f"Bearer {token}"}).json()
        self.assertEqual(me["account"]["profilePicture"], JPEG)

    def test_a_new_account_has_no_picture(self):
        self.register()
        me = self.client.get(ME_URL, headers={"Authorization": f"Bearer {self.sign_in()}"}).json()
        self.assertIsNone(me["account"]["profilePicture"])

    def test_anything_that_is_not_a_small_jpeg_is_rejected(self):
        self.register()
        token = self.sign_in()
        too_large = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff" + b"0" * 300_000).decode()
        fake_jpeg = "data:image/jpeg;base64," + base64.b64encode(b"<svg onload=alert(1)>").decode()
        for picture in [
            None,
            "",
            "data:image/svg+xml;base64,PHN2Zz4=",
            "data:image/jpeg;base64,not-base64!",
            fake_jpeg,
            too_large,
        ]:
            with self.subTest(picture=str(picture)[:40]):
                self.assertEqual(self.update_picture(token, picture).status_code, 400)
        self.assertEqual(Account.objects.get().profile_picture, "")

    def test_a_picture_can_only_be_changed_by_someone_signed_in(self):
        self.register()
        token = self.sign_in()
        for bad_token in ["", "fishfan2024", f"{token}x"]:
            with self.subTest(token=bad_token):
                self.assertEqual(self.update_picture(bad_token, JPEG).status_code, 401)
        self.assertEqual(Account.objects.get().profile_picture, "")

    def test_a_user_can_only_change_their_own_picture(self):
        self.register()
        self.register(email="other@example.com", username="otherangler")
        self.update_picture(self.sign_in(), JPEG)
        self.assertEqual(Account.objects.get(username="otherangler").profile_picture, "")



def angler_url(username, action=""):
    return f"/api/accounts/anglers/{username}/" + (f"{action}/" if action else "")


class FollowTestCase(AccountsTestCase):
    """Two anglers: Alex (fishfan2024) and Jordan (otherangler)."""

    def setUp(self):
        self.register()
        self.register(email="other@example.com", username="otherangler", firstName="Jordan")
        self.alex = self.sign_in("fishfan2024")
        self.jordan = self.sign_in("otherangler")

    def sign_in(self, username):
        return self.post(SIGN_IN_URL, {"username": username, "password": "Fish!2024"}).json()["token"]

    def get_as(self, token, url):
        return self.client.get(url, headers={"Authorization": f"Bearer {token}"})

    def post_as(self, token, url, body=None):
        return self.client.post(
            url,
            data=json.dumps(body or {}),
            content_type="application/json",
            headers={"Authorization": f"Bearer {token}"},
        )

    def search(self, token, text):
        return self.client.get(SEARCH_URL, {"q": text}, headers={"Authorization": f"Bearer {token}"})

    def make_private(self, token):
        return self.post_as(token, PRIVACY_URL, {"isPrivate": True})

    def follows(self):
        # Every follow in the database, as (follower, following, status).
        return [(link.follower.username, link.following.username, link.status) for link in Follow.objects.all()]


class FollowUsersTests(FollowTestCase):
    """User Story 3.1 - Follow Users"""

    def test_ac1_following_a_public_account_needs_no_approval(self):
        response = self.post_as(self.alex, angler_url("otherangler", "follow"))

        self.assertEqual(response.status_code, 200)
        angler = response.json()["angler"]
        self.assertEqual(angler["followStatus"], "following")
        self.assertEqual(angler["followers"], 1)
        self.assertEqual(self.follows(), [("fishfan2024", "otherangler", "accepted")])

    def test_ac2_unfollowing_stops_following(self):
        self.post_as(self.alex, angler_url("otherangler", "follow"))

        response = self.post_as(self.alex, angler_url("otherangler", "unfollow"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["angler"]["followStatus"], "none")
        self.assertEqual(response.json()["angler"]["followers"], 0)
        self.assertEqual(self.follows(), [])

    def test_following_twice_saves_one_follow(self):
        self.post_as(self.alex, angler_url("otherangler", "follow"))
        self.post_as(self.alex, angler_url("otherangler", "follow"))
        self.assertEqual(self.follows(), [("fishfan2024", "otherangler", "accepted")])

    def test_a_user_cannot_follow_themselves(self):
        response = self.post_as(self.alex, angler_url("fishfan2024", "follow"))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.follows(), [])

    def test_an_unknown_angler_is_not_found(self):
        self.assertEqual(self.get_as(self.alex, angler_url("nobodyhere")).status_code, 404)
        self.assertEqual(self.post_as(self.alex, angler_url("nobodyhere", "follow")).status_code, 404)

    def test_following_needs_someone_signed_in(self):
        for bad_token in ["", "fishfan2024", f"{self.alex}x"]:
            with self.subTest(token=bad_token):
                self.assertEqual(self.post_as(bad_token, angler_url("otherangler", "follow")).status_code, 401)
                self.assertEqual(self.post_as(bad_token, angler_url("otherangler", "unfollow")).status_code, 401)
                self.assertEqual(self.get_as(bad_token, angler_url("otherangler")).status_code, 401)
                self.assertEqual(self.search(bad_token, "angler").status_code, 401)
        self.assertEqual(self.follows(), [])

    def test_the_profile_shows_follower_counts_and_no_email(self):
        self.post_as(self.alex, angler_url("otherangler", "follow"))

        jordan = self.get_as(self.alex, angler_url("otherangler")).json()["angler"]
        self.assertEqual((jordan["followers"], jordan["following"]), (1, 0))
        self.assertEqual(jordan["followStatus"], "following")
        self.assertNotIn("email", jordan)

        alex = self.get_as(self.jordan, angler_url("fishfan2024")).json()["angler"]
        self.assertEqual((alex["followers"], alex["following"]), (0, 1))
        self.assertEqual(alex["followStatus"], "none")

    def test_search_finds_other_anglers_but_not_yourself(self):
        found = self.search(self.jordan, "FAN20").json()["anglers"]
        self.assertEqual(found, [{"username": "fishfan2024", "firstName": "Alex", "lastName": "Rivera"}])

        self.assertEqual(self.search(self.alex, "fishfan").json()["anglers"], [])

    def test_search_needs_at_least_3_letters(self):
        for text in ["", "fi", "  f  "]:
            with self.subTest(text=text):
                self.assertEqual(self.search(self.jordan, text).json()["anglers"], [])


class FollowPrivateAccountsTests(FollowTestCase):
    """User Story 3.2 - Follow Private Accounts"""

    def setUp(self):
        super().setUp()
        self.make_private(self.jordan)

    def test_ac1_following_a_private_account_sends_a_request(self):
        response = self.post_as(self.alex, angler_url("otherangler", "follow"))

        angler = response.json()["angler"]
        self.assertEqual(angler["followStatus"], "requested")
        self.assertEqual(angler["followers"], 0)
        self.assertFalse(angler["canViewActivity"])
        self.assertEqual(self.follows(), [("fishfan2024", "otherangler", "requested")])

    def test_ac2_the_private_account_sees_the_request(self):
        self.post_as(self.alex, angler_url("otherangler", "follow"))

        response = self.get_as(self.jordan, REQUESTS_URL)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["requests"],
            [{"username": "fishfan2024", "firstName": "Alex", "lastName": "Rivera"}],
        )

    def test_ac3_an_approved_requester_becomes_a_follower_and_sees_the_activity(self):
        self.post_as(self.alex, angler_url("otherangler", "follow"))

        response = self.post_as(self.jordan, REQUESTS_URL + "fishfan2024/approve/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["requests"], [])
        self.assertEqual(self.follows(), [("fishfan2024", "otherangler", "accepted")])
        jordan = self.get_as(self.alex, angler_url("otherangler")).json()["angler"]
        self.assertEqual(jordan["followStatus"], "following")
        self.assertEqual(jordan["followers"], 1)
        self.assertTrue(jordan["canViewActivity"])

    def test_ac4_a_declined_requester_does_not_become_a_follower(self):
        self.post_as(self.alex, angler_url("otherangler", "follow"))

        response = self.post_as(self.jordan, REQUESTS_URL + "fishfan2024/decline/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["requests"], [])
        self.assertEqual(self.follows(), [])
        jordan = self.get_as(self.alex, angler_url("otherangler")).json()["angler"]
        self.assertEqual(jordan["followStatus"], "none")
        self.assertFalse(jordan["canViewActivity"])

    def test_users_can_only_answer_requests_sent_to_them(self):
        self.post_as(self.alex, angler_url("otherangler", "follow"))

        # Alex tries to approve his own request to Jordan.
        self.assertEqual(self.post_as(self.alex, REQUESTS_URL + "fishfan2024/approve/").status_code, 404)
        self.assertEqual(self.post_as(self.alex, REQUESTS_URL + "otherangler/approve/").status_code, 404)
        for bad_token in ["", "otherangler", f"{self.jordan}x"]:
            with self.subTest(token=bad_token):
                self.assertEqual(self.post_as(bad_token, REQUESTS_URL + "fishfan2024/approve/").status_code, 401)
                self.assertEqual(self.get_as(bad_token, REQUESTS_URL).status_code, 401)
        self.assertEqual(self.follows(), [("fishfan2024", "otherangler", "requested")])

    def test_unfollowing_cancels_a_request(self):
        self.post_as(self.alex, angler_url("otherangler", "follow"))
        self.post_as(self.alex, angler_url("otherangler", "unfollow"))
        self.assertEqual(self.follows(), [])

    def test_the_privacy_setting_is_saved_and_must_be_true_or_false(self):
        self.assertTrue(Account.objects.get(username="otherangler").is_private)
        self.assertFalse(Account.objects.get(username="fishfan2024").is_private)
        me = self.get_as(self.jordan, ME_URL).json()["account"]
        self.assertTrue(me["isPrivate"])

        for value in ["yes", 1, None]:
            with self.subTest(value=value):
                self.assertEqual(self.post_as(self.alex, PRIVACY_URL, {"isPrivate": value}).status_code, 400)
        self.assertFalse(Account.objects.get(username="fishfan2024").is_private)
        self.assertEqual(self.post_as("", PRIVACY_URL, {"isPrivate": True}).status_code, 401)

    def test_going_public_accepts_the_waiting_requests(self):
        self.post_as(self.alex, angler_url("otherangler", "follow"))

        self.post_as(self.jordan, PRIVACY_URL, {"isPrivate": False})

        self.assertEqual(self.follows(), [("fishfan2024", "otherangler", "accepted")])
