# entries/tests/test_entries.py
import uuid
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from authors.models import Author
from entries.models import Entry
from entries.constants import PUBLIC, DELETED

# Django test client serves from "testserver"; we use that in Author FQIDs.
TEST_HOST = "http://testserver/api/"

def make_author(username="sam", serial=None, password="pw", is_staff=True):
    """
    Create a User + Author. Author.id must be an FQID ending with /api/authors/<serial>/
    """
    if serial is None:
        serial = str(uuid.uuid4())
    user, _ = User.objects.get_or_create(username=username)
    user.set_password(password)
    user.is_staff = is_staff
    user.save()

    fqid = f"{TEST_HOST}authors/{serial}/"
    author, _ = Author.objects.get_or_create(
        id=fqid,
        defaults={"host": TEST_HOST, "displayName": username.capitalize(), "user": user},
    )
    return user, author, serial


class EntriesFlowTests(TestCase):
    def setUp(self):
        self.user, self.author, self.serial = make_author()
        self.client.login(username="sam", password="pw")

    def test_create_plaintext_entry(self):
        url = reverse("entries:create", args=[self.serial])
        resp = self.client.post(url, {"title": "Hello", "content": "World"})
        self.assertEqual(resp.status_code, 302, resp.content)
        e = Entry.objects.get(title="Hello")
        self.assertEqual(e.visibility, PUBLIC)
        self.assertEqual(e.content_type, "text/plain")
        self.assertFalse(e.is_deleted)

    def test_edit_entry_retains_id(self):
        e = Entry.objects.create(author=self.author, title="T", content="A")
        url = reverse("entries:edit", args=[self.serial, e.id])
        resp = self.client.post(url, {"title": "T2", "content": "B"})
        self.assertEqual(resp.status_code, 302)
        old_id = e.id
        e.refresh_from_db()
        self.assertEqual(e.id, old_id)
        self.assertEqual(e.title, "T2")
        self.assertEqual(e.content, "B")

    def test_soft_delete_and_visibility(self):
        e = Entry.objects.create(author=self.author, title="T", content="A")
        delete_url = reverse("entries:delete", args=[self.serial, e.id])
        detail_url = reverse("entries:detail", args=[self.serial, e.id])

        resp_anon = self.client.get(detail_url)
        self.assertEqual(resp_anon.status_code, 200)

        resp = self.client.post(delete_url)
        self.assertEqual(resp.status_code, 302)
        e.refresh_from_db()
        self.assertTrue(e.is_deleted)
        self.assertEqual(e.visibility, DELETED)

        self.client.logout()
        resp_anon = self.client.get(detail_url)
        self.assertEqual(resp_anon.status_code, 404)
        self.client.login(username="sam", password="pw")
        resp_anon = self.client.get(detail_url)
        self.assertEqual(resp_anon.status_code, 200)

    def test_permissions_other_user_cannot_edit_or_delete(self):
        e = Entry.objects.create(author=self.author, title="Mine", content="x")
        other_user, other_author, other_serial = make_author(username="alex", is_staff=False)
        self.client.logout()
        self.client.login(username="alex", password="pw")

        edit_url = reverse("entries:edit", args=[self.serial, e.id])
        del_url = reverse("entries:delete", args=[self.serial, e.id])

        self.assertEqual(self.client.post(edit_url, {"title":"noop","content":"noop"}).status_code, 403)
        self.assertEqual(self.client.post(del_url).status_code, 403)

    def test_detail_404_for_wrong_author_in_url(self):
        e = Entry.objects.create(author=self.author, title="X", content="Y")
        bogus_serial = "does-not-exist"
        url = reverse("entries:detail", args=[bogus_serial, e.id])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_get_absolute_url_builds_correct_path(self):
        e = Entry.objects.create(author=self.author, title="T", content="A")
        path = e.get_absolute_url()
        self.assertIn(f"/authors/{self.serial}/entries/{e.id}/", path)


class AuthGuardTests(TestCase):
    def setUp(self):
        _, self.author, self.serial = make_author()

    def test_create_requires_login(self):
        url = reverse("entries:create", args=[self.serial])
        resp = self.client.post(url, {"title": "Hi", "content": "x"})
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/accounts/login/", resp["Location"])
