from django.test import TestCase
from django.utils import timezone
from .models import Account, Catch, Follow
from .session_security import issue_session

class CatchTests(TestCase):
    def setUp(self):
        self.a, self.b, self.c = [Account.objects.create(username=n, email=n+"@example.com", first_name=n, last_name="Test", password="unused", is_private=(n=="privateuser")) for n in ("vieweruser", "publicuser", "privateuser")]
        self.headers = {"HTTP_AUTHORIZATION": "Bearer " + issue_session(self.a)}
        self.base = "/api/accounts/"
        self.data = {"species":"Bass", "weightLb":2.5, "location":"Lake", "caughtAt":timezone.localdate().isoformat()}
        for a in (self.b,self.c):
            Catch.objects.create(account=a, species="Bass", weight_lb=2, location="Lake", caught_at=timezone.localdate())

    def get(self, path):
        return self.client.get(self.base+path, **self.headers)

    def post(self, data):
        return self.client.post(self.base+"me/catches/", data, content_type="application/json", **self.headers)

    def test_create_and_ownership(self):
        self.assertEqual(self.post({**self.data,"account":str(self.b.pk)}).status_code,201)
        self.assertEqual(Catch.objects.filter(account=self.a).count(),1)
        self.assertEqual(len(self.get("me/catches/").json()["catches"]),1)
        self.a.username="renameduser"
        self.a.save(update_fields=["username"])
        self.assertEqual(len(self.get("me/catches/").json()["catches"]),1)

    def test_invalid(self):
        for change in ({"weightLb":True},{"weightLb":-1},{"weightLb":"2"},{"caughtAt":"9999-01-01"},{"species":""},{"location":""}):
            self.assertEqual(self.post({**self.data,**change}).status_code,400)
        self.assertFalse(Catch.objects.filter(account=self.a).exists())

    def test_unauthenticated(self):
        for path in ("me/catches/","me/following/catches/","anglers/publicuser/catches/","anglers/publicuser/compare/"):
            self.assertEqual(self.client.get(self.base+path).status_code,401)
        self.assertEqual(self.client.post(self.base+"me/catches/",self.data,content_type="application/json").status_code,401)

    def test_public_and_private(self):
        for suffix in ("catches/","compare/"):
            self.assertEqual(self.get("anglers/publicuser/"+suffix).status_code,200)
            self.assertEqual(self.get("anglers/privateuser/"+suffix).status_code,403)
        link=Follow.objects.create(follower=self.a,following=self.c,status=Follow.Status.REQUESTED)
        self.assertEqual(self.get("anglers/privateuser/compare/").status_code,403)
        link.status=Follow.Status.ACCEPTED
        link.save(update_fields=["status"])
        self.assertEqual(len(self.get("anglers/privateuser/compare/").json()["other"]["catches"]),1)
        link.delete()
        self.assertEqual(self.get("anglers/privateuser/catches/").status_code,403)

    def test_timeline(self):
        self.assertEqual(self.get("me/following/catches/").json()["catches"],[])
        Follow.objects.create(follower=self.a,following=self.b)
        link=Follow.objects.create(follower=self.a,following=self.c,status=Follow.Status.REQUESTED)
        self.assertEqual([c["angler"]["username"] for c in self.get("me/following/catches/").json()["catches"]],["publicuser"])
        link.status=Follow.Status.ACCEPTED
        link.save(update_fields=["status"])
        self.assertEqual(len(self.get("me/following/catches/").json()["catches"]),2)
        link.delete()
        self.assertEqual(len(self.get("me/following/catches/").json()["catches"]),1)
