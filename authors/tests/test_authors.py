import uuid
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User

from authors.models import Author
from entries.models import Entry
from entries.constants import PUBLIC, DELETED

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

class AuthorTest(TestCase):

    def setUp(self):
        self.user, self.author, self.serial = make_author()
        self.client.login(username="user", password="pw")

    def test_author_url_consistent(self):
        prof_url = reverse("authors:author_profile", args=[self.serial])
        before = self.client.get(prof_url)
        self.assertEqual(before.status_code, 200)

        self.author.display_name = "testing"
        self.author.save()
        self.author.refresh_from_db()

        after = self.client.get(prof_url)
        self.assertEqual(after.status_code, 200)

    def test_delete_author(self):
        prof_url = reverse("authors:author_profile", args=[self.serial])
        before = self.client.get(prof_url)
        self.assertEqual(before.status_code, 200)

        self.author.delete()

        after = self.client.get(prof_url)
        self.assertEqual(after.status_code, 404)
    
    def test_multiple_author(self):
        u1, a1, s1 = make_author("bobby")
        u2, a2, s2 = make_author("timmy")

        url1 = reverse("authors:author_profile", args=[s1])
        url2 = reverse("authors:author_profile", args=[s2])

        self.assertNotEqual(s1, s2)

        resp1 = self.client.get(url1)
        self.assertEqual(resp1.status_code, 200)

        resp2 = self.client.get(url2)
        self.assertEqual(resp2.status_code, 200)

    def test_author_profile_page(self):
        prof_url = reverse("authors:author_profile", args=[self.serial])
        self.client.logout()
        resp = self.client.get(prof_url)

        self.assertEqual(resp.status_code, 200)

    def test_nonexisting_author(self):
        id = str(uuid.uuid4())
        prof_url = reverse("authors:author_profile", args=[id])
        self.client.logout()
        resp = self.client.get(prof_url)

        self.assertEqual(resp.status_code, 404)

    def test_edit_profile(self):
        prof_url = reverse("authors:author_profile", args=[self.serial])
        before = self.client.get(prof_url)
        self.assertEqual(before.status_code, 200)

        self.author.display_name = "testing"
        self.author.bio = "test bio"
        self.author.profile_image = "https://bocdn.ecotree.green/blog/0001/01/ad46dbb447cd0e9a6aeecd64cc2bd332b0cbcb79.jpeg?d=1920x1080"
        self.author.github = "https://github.com/tester"
        self.author.save()
        self.author.refresh_from_db()

        after = self.client.get(prof_url)
        self.assertEqual(after.status_code, 200)
        self.assertEqual(self.author.display_name, "testing")
        self.assertEqual(self.author.bio, "test bio")
        self.assertEqual(self.author.profile_image, "https://bocdn.ecotree.green/blog/0001/01/ad46dbb447cd0e9a6aeecd64cc2bd332b0cbcb79.jpeg?d=1920x1080")
        self.assertEqual(self.author.github, "https://github.com/tester")

    def test_cant_edit_profile(self):
        other_user, other_author, other_serial = make_author(username="intruder", is_staff=False)

        # Log in as the other user
        self.client.logout()
        self.client.login(username="intruder", password="pw")

        edit_url = reverse("authors:edit_profile", args=[self.serial])

        # Attempt to change the owner's profile
        resp = self.client.post(edit_url, {
            "display_name": "Hacked Name",
            "bio": "hacked bio",
            "profile_image": "https://evil.com/avatar.png",
            "github": "intruderGH",
        })

        # Your project might use 403 or redirect; use the one you actually do.
        self.assertEqual(resp.status_code, 404)

        # Original author's data should remain unchanged
        self.author.refresh_from_db()
        self.assertNotEqual(self.author.display_name, "Hacked Name")
        self.assertNotEqual(self.author.bio, "hacked bio")
        self.assertNotEqual(self.author.github, "intruderGH")

    def test_author_can_edit_profile(self):
        edit_url = reverse("authors:edit_profile", args=[self.serial])
        resp = self.client.get(edit_url)

        self.assertEqual(resp.status_code, 200)

    def test_logged_out_cant_edit(self):
        self.client.logout()
        edit_url = reverse("authors:edit_profile", args=[self.serial])
        resp = self.client.get(edit_url)

        self.assertEqual(resp.status_code, 302)