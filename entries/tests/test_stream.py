# entries/tests/test_stream.py
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User

from authors.models import Author
from entries.models import Entry
from social.models import Follow


# The following tests were revised with ChatGPT, OpenAI, "How do I refine these tests so I cover all the user stories of stream", 2025-11-12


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
        """As an author, I want a "stream" which shows all the entries I should know about, so I don't have to switch between different pages."""
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/accounts/login/", resp["Location"])

    def test_public_visible(self):
        """As an author, I want my stream page to show me all the public entries my node knows about, so I can find new people to follow."""
        self.client.login(username="alice", password="pw")
        Entry.objects.create(author=self.authorB, title="Bob Public", content="p", visibility="PUBLIC")
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Bob Public", resp.content)
    
    def test_stream_combined_visibility_rules(self):
        """As an author, I want a "stream" which shows all the entries I should know about, so I don't have to switch between different pages."""
        self.client.login(username="alice", password="pw")

        Entry.objects.create(author=self.authorB, title="Bob Public", content="p", visibility="PUBLIC")
        Entry.objects.create(author=self.authorB, title="Bob Private", content="x", visibility="PRIVATE")

        Follow.objects.create(from_author=self.authorA, to_author=self.authorB, status="approved")
        Entry.objects.create(author=self.authorB, title="Bob Unlisted", content="u", visibility="UNLISTED")

        Follow.objects.create(from_author=self.authorB, to_author=self.authorA, status="approved")
        Entry.objects.create(author=self.authorB, title="Bob Friends", content="f", visibility="FRIENDS")

        resp = self.client.get(self.url)
        html = resp.content.decode()

        self.assertIn("Bob Public", html)
        self.assertIn("Bob Unlisted", html)
        self.assertIn("Bob Friends", html)
        self.assertNotIn("Bob Private", html)



    def test_unlisted_requires_approved_follow(self):
        """As an author, I want a "stream" which shows all the entries I should know about, so I don't have to switch between different pages."""
        self.client.login(username="alice", password="pw")
        
        Entry.objects.create(author=self.authorB, title="Bob Unlisted", content="u", visibility="UNLISTED")
        resp = self.client.get(self.url)
        self.assertNotIn(b"Bob Unlisted", resp.content)

        Follow.objects.create(from_author=self.authorA, to_author=self.authorB, status="pending")
        resp = self.client.get(self.url)
        self.assertNotIn(b"Bob Unlisted", resp.content)

        Follow.objects.filter(from_author=self.authorA, to_author=self.authorB).update(status="approved")
        resp = self.client.get(self.url)
        self.assertIn(b"Bob Unlisted", resp.content)

    def test_friends_only_requires_mutual_approved(self):
        """As an author, I want my stream page to show me all the unlisted and friends-only entries of all the authors I follow."""
        self.client.login(username="alice", password="pw")
        Entry.objects.create(author=self.authorB, title="Bob Friends", content="f", visibility="FRIENDS")

        Follow.objects.create(from_author=self.authorA, to_author=self.authorB, status="approved")
        resp = self.client.get(self.url)
        self.assertNotIn(b"Bob Friends", resp.content)

        Follow.objects.create(from_author=self.authorB, to_author=self.authorA, status="approved")
        resp = self.client.get(self.url)
        self.assertIn(b"Bob Friends", resp.content)

    def test_deleted_hidden_from_stream(self):
        """As an author, I want my stream page to show me all the unlisted and friends-only entries of all the authors I follow."""
        self.client.login(username="alice", password="pw")
        Entry.objects.create(author=self.authorB, title="Should Hide", content="x", visibility="PUBLIC", is_deleted=True)
        resp = self.client.get(self.url)
        self.assertNotIn(b"Should Hide", resp.content)

    def test_sorted_newest_first_by_updated_at(self):
        """As an author, I want my stream page to show me the most recent version of an entry if it has been edited."""
        self.client.login(username="alice", password="pw")
        e1 = Entry.objects.create(author=self.authorB, title="Older", content="x", visibility="PUBLIC")
        e2 = Entry.objects.create(author=self.authorB, title="Newer", content="y", visibility="PUBLIC")

        e1.title = "Older (edited)"
        e1.save()

        resp = self.client.get(self.url)
        html = resp.content.decode()
        self.assertTrue(0 <= html.find("Older (edited)") < html.find("Newer"))


    def test_unlisted_not_visible_when_only_reverse_follow(self):
        """As an author, I want my stream page to show me all the unlisted and friends-only entries of all the authors I follow."""
        self.client.login(username="alice", password="pw")
        Entry.objects.create(author=self.authorB, title="Bob Unlisted Rev", content="u", visibility="UNLISTED")

        Follow.objects.create(from_author=self.authorB, to_author=self.authorA, status="approved")
        resp = self.client.get(self.url)
        self.assertNotIn(b"Bob Unlisted Rev", resp.content)

    def test_friends_not_visible_when_only_reverse_follow(self):
        """As an author, I want my stream page to show me all the unlisted and friends-only entries of all the authors I follow."""
        self.client.login(username="alice", password="pw")
        Entry.objects.create(author=self.authorB, title="Bob Friends Rev", content="f", visibility="FRIENDS")

        Follow.objects.create(from_author=self.authorB, to_author=self.authorA, status="approved")
        resp = self.client.get(self.url)
        self.assertNotIn(b"Bob Friends Rev", resp.content)

    def test_private_entries_from_others_never_visible(self):
        """As an author, I want my stream page to show me all the unlisted and friends-only entries of all the authors I follow."""
        self.client.login(username="alice", password="pw")
        Entry.objects.create(author=self.authorB, title="Bob Private", content="s", visibility="PRIVATE")

        Follow.objects.create(from_author=self.authorA, to_author=self.authorB, status="approved")
        Follow.objects.create(from_author=self.authorB, to_author=self.authorA, status="approved")

        resp = self.client.get(self.url)
        self.assertNotIn(b"Bob Private", resp.content)

    def test_deleted_entries_filtered_when_mixed(self):
        """As an author, I want my stream page to not show me entries that have been deleted."""
        self.client.login(username="alice", password="pw")

        Entry.objects.create(author=self.authorB, title="Visible Post", content="x", visibility="PUBLIC", is_deleted=False)
        Entry.objects.create(author=self.authorB, title="Deleted Post", content="x", visibility="PUBLIC", is_deleted=True)

        resp = self.client.get(self.url)
        html = resp.content.decode()

        self.assertIn("Visible Post", html)
        self.assertNotIn("Deleted Post", html)

    def test_stream_limits_to_50(self):
        """ As an author, I want a "stream" which shows all the entries I should know about, so I don't have to switch between different pages."""
        self.client.login(username="alice", password="pw")

        for i in range(60):
            Entry.objects.create(author=self.authorB, title=f"Post {i}", content="x", visibility="PUBLIC")

        resp = self.client.get(self.url)
        entries = list(resp.context["entries"])

        self.assertEqual(len(entries), 50)
        titles = {e.title for e in entries}
        self.assertIn("Post 59", titles)
        self.assertNotIn("Post 0", titles)

    def test_edited_entry_updates_content(self):
        """As an author, I want my stream page to show me the most recent version of an entry if it has been edited."""
        self.client.login(username="alice", password="pw")

        entry = Entry.objects.create(author=self.authorB, title="Old Title", content="x", visibility="PUBLIC")
        entry.title = "New Title"
        entry.save()

        resp = self.client.get(self.url)
        html = resp.content.decode()

        self.assertIn("New Title", html)
        self.assertNotIn("Old Title", html)


    

