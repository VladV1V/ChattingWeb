# entries/tests/test_stream.py
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User

from authors.models import Author
from entries.models import Entry
from social.models import Follow

def make_author(username, password="pw"):
    user = User.objects.create_user(username=username, password=password)
    author = Author.objects.create(user=user, display_name=username, host="http://testserver/", is_approved=True)
    return user, author
class TestStream(TestCase):
    def setUp(self):
        self.userA, self.authorA = make_author("alice")
        self.userB, self.authorB = make_author("bob")
        self.url = reverse("entries:stream")

    def test_login_required(self):
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/accounts/login/", resp["Location"])

    def test_public_visible(self):
        self.client.login(username="alice", password="pw")
        Entry.objects.create(author=self.authorB, title="Bob Public", content="p", visibility="PUBLIC")
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Bob Public", resp.content)

    def test_unlisted_requires_approved_follow(self):
        self.client.login(username="alice", password="pw")
        # Not following yet so should NOT see
        Entry.objects.create(author=self.authorB, title="Bob Unlisted", content="u", visibility="UNLISTED")
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn(b"Bob Unlisted", resp.content)

        # Follow pending so still should NOT see
        Follow.objects.create(from_author=self.authorA, to_author=self.authorB, status="pending")
        resp = self.client.get(self.url)
        self.assertNotIn(b"Bob Unlisted", resp.content)

        # Approved follow so now visible
        Follow.objects.filter(from_author=self.authorA, to_author=self.authorB).update(status="approved")
        resp = self.client.get(self.url)
        self.assertIn(b"Bob Unlisted", resp.content)

    def test_friends_only_requires_mutual_approved(self):
        self.client.login(username="alice", password="pw")
        Entry.objects.create(author=self.authorB, title="Bob Friends", content="f", visibility="FRIENDS")

        # Only A to B approved: NOT visible
        Follow.objects.create(from_author=self.authorA, to_author=self.authorB, status="approved")
        resp = self.client.get(self.url)
        self.assertNotIn(b"Bob Friends", resp.content)

        # Now B to A approved too: visible
        Follow.objects.create(from_author=self.authorB, to_author=self.authorA, status="approved")
        resp = self.client.get(self.url)
        self.assertIn(b"Bob Friends", resp.content)

    def test_deleted_hidden_from_stream(self):
        self.client.login(username="alice", password="pw")
        Entry.objects.create(author=self.authorB, title="Should Hide", content="x", visibility="PUBLIC", is_deleted=True)
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn(b"Should Hide", resp.content)

    def test_sorted_newest_first_by_updated_at(self):
        self.client.login(username="alice", password="pw")
        e1 = Entry.objects.create(author=self.authorB, title="Older", content="x", visibility="PUBLIC")
        e2 = Entry.objects.create(author=self.authorB, title="Newer", content="y", visibility="PUBLIC")

        # Edit e1 to bump updated_at so it should appear before e2
        e1.title = "Older (edited)"
        e1.save()

        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode()
        self.assertTrue(0 <= html.find("Older (edited)") < html.find("Newer"))
