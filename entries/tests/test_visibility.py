import uuid
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User

from authors.models import Author
from entries.models import Entry
from social.models import Follow
from entries.constants import PUBLIC, DELETED, UNLISTED, FRIENDS

TEST_HOST = "http://testserver/api/" 


def make_author(username="user", serial=None, password="pw", is_staff=True):
    """
    Create a User + Author that matches the current Author model:
    * UUID primary key for Author.id
    * display field may be `display_name` or `displayName` (we detect it)
    """
    if serial is None:
        serial = str(uuid.uuid4())

    user, _ = User.objects.get_or_create(username=username)
    user.set_password(password)
    user.is_staff = is_staff
    user.save()

    author_field_names = {f.name for f in Author._meta.get_fields()}
    display_field = "display_name" if "display_name" in author_field_names else "displayName"

    author, _ = Author.objects.get_or_create(
        id=serial,  # UUID primary key
        defaults={
            "host": TEST_HOST,
            display_field: username.capitalize(),
            "user": user,
            "is_approved": True,
        },
    )
    return user, author, serial


class EntriesFlowTests(TestCase):
    def setUp(self):
        self.user, self.author, self.serial = make_author()
        self.client.login(username="user", password="pw")

    def test_make_public(self):
        url = reverse("entries:create", args=[self.serial])
        resp = self.client.post(url, {"title": "Public", "content": "Hello", "visibility": PUBLIC})
        self.assertEqual(resp.status_code, 302)
        entry = Entry.objects.get(title="Public")

        u1, a1, s1 = make_author(username="tester",password="test1432", is_staff=False)
        self.client.logout()
        self.client.login(username="tester", password="test1432")
        detail_url = reverse("entries:detail", args=[self.serial, entry.id])
        resp2 = self.client.get(detail_url)
        self.assertEqual(resp2.status_code, 200)

    def test_view_unlisted_link(self):
        url = reverse("entries:create", args=[self.serial])
        resp = self.client.post(url, {"title": "unlisted", "content": "Hello", "visibility": UNLISTED})
        self.assertEqual(resp.status_code, 302)
        entry = Entry.objects.get(title="unlisted")

        self.client.logout()
        detail_url = reverse("entries:detail", args=[self.serial, entry.id])
        resp2 = self.client.get(detail_url)
        self.assertEqual(resp2.status_code, 200)

    def test_view_unlisted_follow(self):
        url = reverse("entries:create", args=[self.serial])
        resp = self.client.post(url, {"title": "unlisted", "content": "Hello", "visibility": UNLISTED})
        self.assertEqual(resp.status_code, 302)
        entry = Entry.objects.get(title="unlisted")

        u1, a1, s1 = make_author(username="tester",password="test1432", is_staff=False)
        self.client.logout()
        self.client.login(username="tester", password="test1432")
        Follow.objects.create(from_author=a1, to_author=self.author, status="approved")
        detail_url = reverse("entries:detail", args=[self.serial, entry.id])
        resp2 = self.client.get(detail_url)
        self.assertEqual(resp2.status_code, 200)

    def test_view_not_friends(self):
        url = reverse("entries:create", args=[self.serial])
        resp = self.client.post(url, {"title": "unlisted", "content": "Hello", "visibility": FRIENDS})
        self.assertEqual(resp.status_code, 302)
        entry = Entry.objects.get(title="unlisted")
        
        u1, a1, s1 = make_author(username="tester",password="test1432", is_staff=False)
        self.client.logout()
        self.client.login(username="tester", password="test1432")
        detail_url = reverse("entries:detail", args=[self.serial, entry.id])
        resp2 = self.client.get(detail_url)
        self.assertEqual(resp2.status_code, 404)

    def test_view_friends(self):
        url = reverse("entries:create", args=[self.serial])
        resp = self.client.post(url, {"title": "unlisted", "content": "Hello", "visibility": FRIENDS})
        self.assertEqual(resp.status_code, 302)
        entry = Entry.objects.get(title="unlisted")
        
        u1, a1, s1 = make_author(username="tester",password="test1432", is_staff=False)
        Follow.objects.create(from_author=a1, to_author=self.author, status="approved")
        Follow.objects.create(from_author=self.author, to_author=a1, status="approved")
        self.client.logout()
        self.client.login(username="tester", password="test1432")
        detail_url = reverse("entries:detail", args=[self.serial, entry.id])
        resp2 = self.client.get(detail_url)
        self.assertEqual(resp2.status_code, 200)

    def test_view_one_follow(self):
        url = reverse("entries:create", args=[self.serial])
        resp = self.client.post(url, {"title": "unlisted", "content": "Hello", "visibility": FRIENDS})
        self.assertEqual(resp.status_code, 302)
        entry = Entry.objects.get(title="unlisted")
        
        u1, a1, s1 = make_author(username="tester",password="test1432", is_staff=False)
        Follow.objects.create(from_author=a1, to_author=self.author, status="approved")
        self.client.logout()
        self.client.login(username="tester", password="test1432")
        detail_url = reverse("entries:detail", args=[self.serial, entry.id])
        resp2 = self.client.get(detail_url)
        self.assertEqual(resp2.status_code, 404)

    def test_stream_view(self):
        u1, a1, s1 = make_author(username="tester",password="test1432", is_staff=False)
        self.client.logout()
        self.client.login(username="tester", password="test1432")
        Follow.objects.create(from_author=a1, to_author=self.author, status="approved")
        Follow.objects.create(from_author=self.author, to_author=a1, status="approved")

        public = Entry.objects.create(author=self.author, title="public", content="test", visibility=PUBLIC)
        unlisted = Entry.objects.create(author=self.author, title="unlisted", content="test", visibility=UNLISTED)
        friend = Entry.objects.create(author=self.author, title="friends", content="test", visibility=FRIENDS)

        stream_url = reverse("entries:stream")
        resp = self.client.get(stream_url)
        html = resp.content.decode()

        self.assertIn("public", html)
        self.assertIn("unlisted", html)
        self.assertIn("friends", html)

    def test_stream_view_not_friends(self):
        u1, a1, s1 = make_author(username="tester",password="test1432", is_staff=False)
        self.client.logout()
        self.client.login(username="tester", password="test1432")
        Follow.objects.create(from_author=a1, to_author=self.author, status="approved")

        public = Entry.objects.create(author=self.author, title="public", content="test", visibility=PUBLIC)
        unlisted = Entry.objects.create(author=self.author, title="unlisted", content="test", visibility=UNLISTED)
        friend = Entry.objects.create(author=self.author, title="friends", content="test", visibility=FRIENDS)

        stream_url = reverse("entries:stream")
        resp = self.client.get(stream_url)
        html = resp.content.decode()
        self.assertIn("public", html)
        self.assertIn("unlisted", html)
        self.assertNotIn("friends", html)

    def test_steam_view_not_follow(self):
        u1, a1, s1 = make_author(username="tester",password="test1432", is_staff=False)
        self.client.logout()
        self.client.login(username="tester", password="test1432")

        public = Entry.objects.create(author=self.author, title="public", content="test", visibility=PUBLIC)
        unlisted = Entry.objects.create(author=self.author, title="unlisted", content="test", visibility=UNLISTED)
        friend = Entry.objects.create(author=self.author, title="friends", content="test", visibility=FRIENDS)

        stream_url = reverse("entries:stream")
        resp = self.client.get(stream_url)
        html = resp.content.decode()
        self.assertIn("public", html)
        self.assertNotIn("unlisted", html)
        self.assertNotIn("friends", html)
    
    def test_logged_out_link(self):
        public = Entry.objects.create(author=self.author, title="public", content="test", visibility=PUBLIC)
        unlisted = Entry.objects.create(author=self.author, title="unlisted", content="test", visibility=UNLISTED)
        self.client.logout()

        public_url = reverse("entries:detail", args=[self.serial, public.id])
        resp = self.client.get(public_url)
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode()
        self.assertIn("public", html)

        unlisted_url = reverse("entries:detail", args=[self.serial, unlisted.id])
        resp = self.client.get(unlisted_url)
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode()
        self.assertIn("unlisted", html)

    def test_creator_can_view_own_entries(self):
        url = reverse("entries:create", args=[self.serial])
        for v in [PUBLIC, UNLISTED, FRIENDS]:
            self.client.post(url, {"title": f"mine-{v}", "content": "x", "visibility": v})

        for v in [PUBLIC, UNLISTED, FRIENDS]:
            entry = Entry.objects.get(title=f"mine-{v}")
            detail = reverse("entries:detail", args=[self.serial, entry.id])
            resp = self.client.get(detail)
            self.assertEqual(resp.status_code, 200)
            self.assertIn(f"mine-{v}", resp.content.decode())



    def test_admin_can_view_deleted_entry(self):
        entry = Entry.objects.create(author=self.author, title="deladmin", content="x", visibility=PUBLIC)
        entry.status = DELETED
        entry.save()

        admin, admin_author, s_admin = make_author(username="admin", password="pw3", is_staff=True)
        self.client.logout()
        self.client.login(username="admin", password="pw3")

        detail = reverse("entries:detail", args=[self.serial, entry.id])
        resp = self.client.get(detail)
        self.assertEqual(resp.status_code, 200)

    def test_unlisted_link_visible_without_follow(self):
        entry = Entry.objects.create(author=self.author, title="unl-link", content="x", visibility=UNLISTED)
        self.client.logout()

        detail = reverse("entries:detail", args=[self.serial, entry.id])
        resp = self.client.get(detail)
        self.assertEqual(resp.status_code, 200)
        self.assertIn("unl-link", resp.content.decode())

    def test_friends_only_not_visible_by_link(self):
        entry = Entry.objects.create(author=self.author, title="fr-link", content="x", visibility=FRIENDS)
        self.client.logout()

        detail = reverse("entries:detail", args=[self.serial, entry.id])
        resp = self.client.get(detail)
        self.assertEqual(resp.status_code, 404)

    def test_follower_sees_unlisted_but_not_friends_in_stream(self):
        u1, a1, s1 = make_author(username="viewer1", password="pw4", is_staff=False)
        Follow.objects.create(from_author=a1, to_author=self.author, status="approved")

        self.client.logout()
        self.client.login(username="viewer1", password="pw4")

        Entry.objects.create(author=self.author, title="pub2", content="x", visibility=PUBLIC)
        Entry.objects.create(author=self.author, title="unl2", content="x", visibility=UNLISTED)
        Entry.objects.create(author=self.author, title="fr2", content="x", visibility=FRIENDS)

        stream = reverse("entries:stream")
        resp = self.client.get(stream)
        html = resp.content.decode()

        self.assertIn("pub2", html)
        self.assertIn("unl2", html)
        self.assertNotIn("fr2", html)

    def test_mutual_follow_sees_friends_in_stream(self):
        u1, a1, s1 = make_author(username="viewer2", password="pw5", is_staff=False)
        Follow.objects.create(from_author=a1, to_author=self.author, status="approved")
        Follow.objects.create(from_author=self.author, to_author=a1, status="approved")

        self.client.logout()
        self.client.login(username="viewer2", password="pw5")

        Entry.objects.create(author=self.author, title="fr-mutual", content="x", visibility=FRIENDS)

        stream = reverse("entries:stream")
        resp = self.client.get(stream)
        html = resp.content.decode()

        self.assertIn("fr-mutual", html)


