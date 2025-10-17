from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from authors.models import Author
from entries.models import Entry
from entries.constants import PUBLIC, DELETED
import uuid

class EntriesFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("sam", password="pw")
        self.client.login(username="sam", password="pw")
        self.serial = str(uuid.uuid4())
        self.fqid = f"http://testserver/api/authors/{self.serial}/"
        self.author = Author.objects.create(
            id=self.fqid,
            host="http://testserver/api/",
            displayName="Sam",
            user=self.user,
        )

    def test_create_plaintext_entry(self):
        url = reverse("entries:create", args=[self.serial])
        resp = self.client.post(url, {"title": "Hello", "content": "World"})
        self.assertEqual(resp.status_code, 302)
        e = Entry.objects.get(title="Hello")
        self.assertEqual(e.visibility, PUBLIC)
        self.assertEqual(e.content_type, "text/plain")
        self.assertFalse(e.is_deleted)

    def test_edit_entry_retains_id(self):
        e = Entry.objects.create(author=self.author, title="T", content="A")
        url = reverse("entries:edit", args=[self.serial, e.id])
        resp = self.client.post(url, {"title": "T2", "content": "B"})
        self.assertEqual(resp.status_code, 302)
        e.refresh_from_db()
        self.assertEqual(e.title, "T2")
        self.assertEqual(e.content, "B")

    def test_soft_delete_and_visibility(self):
        e = Entry.objects.create(author=self.author, title="T", content="A")
        delete_url = reverse("entries:delete", args=[self.serial, e.id])
        detail_url = reverse("entries:detail", args=[self.serial, e.id])

        # delete
        resp = self.client.post(delete_url)
        self.assertEqual(resp.status_code, 302)
        e.refresh_from_db()
        self.assertTrue(e.is_deleted)
        self.assertEqual(e.visibility, DELETED)

        # owner can still view
        resp_owner = self.client.get(detail_url)
        self.assertEqual(resp_owner.status_code, 200)

        # anonymous cannot view
        self.client.logout()
        resp_anon = self.client.get(detail_url)
        self.assertEqual(resp_anon.status_code, 404)
