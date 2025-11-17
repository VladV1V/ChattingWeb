import uuid
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User

from authors.models import Author
from entries.models import Entry
from entries.constants import PUBLIC, DELETED, FRIENDS, UNLISTED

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

# The following tests were revised with ChatGPT, OpenAI, "How do I refine these tests so I cover all the user stories of authors with entries", 2025-11-12

class AuthorEntriesTest(TestCase):

    def setUp(self):
        self.user, self.author, self.serial = make_author()
        self.client.login(username="user", password="pw")

    def test_show_public(self):
        """As an author, I want my profile page to show my public entries (most recent first), so they can decide if they want to follow me."""
        prof_url = reverse("authors:author_profile", args=[self.serial])
        e = Entry.objects.create(author=self.author, title="Mine", content="x", visibility="PUBLIC")
        e2 = Entry.objects.create(author=self.author, title="second", content="test", visibility="PUBLIC")

        resp = self.client.get(prof_url)
        self.assertContains(resp, e.title)
        self.assertContains(resp, e2.title)

    def test_entry_order(self):
        """As an author, I want my profile page to show my public entries (most recent first), so they can decide if they want to follow me."""
        prof_url = reverse("authors:author_profile", args=[self.serial])
        e = Entry.objects.create(author=self.author, title="Older", content="x", visibility="PUBLIC")
        e2 = Entry.objects.create(author=self.author, title="Newer", content="test", visibility="PUBLIC")

        resp = self.client.get(prof_url)
        content = resp.content.decode()
        older_position = content.find("Older")
        newer_position = content.find("Newer")
        self.assertLess(newer_position, older_position)

    def test_not_suppose_to_show(self):
        """As an author, I want my profile page to show my public entries (most recent first), so they can decide if they want to follow me."""
        prof_url = reverse("authors:author_profile", args=[self.serial])
        e = Entry.objects.create(author=self.author, title="Mine", content="x", visibility="DELETED", is_deleted=True)

        resp = self.client.get(prof_url)
        self.assertNotContains(resp, e.title)