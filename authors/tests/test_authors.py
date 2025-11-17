import uuid
from django.test import TestCase, override_settings
from django.urls import reverse
from django.contrib.auth.models import User

from authors.models import Author
from entries.models import Entry
from entries.constants import PUBLIC, DELETED

TEST_HOST = "http://testserver/api/" 


# The following tests were revised with ChatGPT, OpenAI, "How do I refine these tests so I cover all the user stories of identity", 2025-11-11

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
        """As an author, I want a consistent identity per node, so that URLs to me/my entries are predictable and don't stop working."""
        prof_url = reverse("authors:author_profile", args=[self.serial])
        before = self.client.get(prof_url)
        self.assertEqual(before.status_code, 200)

        self.author.display_name = "testing"
        self.author.save()
        self.author.refresh_from_db()

        after = self.client.get(prof_url)
        self.assertEqual(after.status_code, 200)

    def test_delete_author(self):
        """As an author, I want a consistent identity per node, so that URLs to me/my entries are predictable and don't stop working."""
        prof_url = reverse("authors:author_profile", args=[self.serial])
        before = self.client.get(prof_url)
        self.assertEqual(before.status_code, 200)

        self.author.delete()

        after = self.client.get(prof_url)
        self.assertEqual(after.status_code, 404)
    
    def test_multiple_author(self):
        """As a node admin, I want to host multiple authors on my node, so I can have a friendly online community."""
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
        """As an author, I want a public page with my profile information, so that I can link people to it."""
        prof_url = reverse("authors:author_profile", args=[self.serial])
        self.client.logout()
        resp = self.client.get(prof_url)

        self.assertEqual(resp.status_code, 200)

    def test_nonexisting_author(self):
        """As an author, I want a consistent identity per node, so that URLs to me/my entries are predictable and don't stop working."""
        id = str(uuid.uuid4())
        prof_url = reverse("authors:author_profile", args=[id])
        self.client.logout()
        resp = self.client.get(prof_url)

        self.assertEqual(resp.status_code, 404)

    def test_edit_profile(self):
        """As an author, I want to be able to edit my profile: name, description, picture, and GitHub."""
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
        """As an author, I want to be able to edit my profile: name, description, picture, and GitHub."""
        other_user, other_author, other_serial = make_author(username="intruder", is_staff=False)


        self.client.logout()
        self.client.login(username="intruder", password="pw")

        edit_url = reverse("authors:edit_profile", args=[self.serial])

        resp = self.client.post(edit_url, {
            "display_name": "Hacked Name",
            "bio": "hacked bio",
            "profile_image": "https://evil.com/avatar.png",
            "github": "intruderGH",
        })

        self.assertEqual(resp.status_code, 404)

        self.author.refresh_from_db()
        self.assertNotEqual(self.author.display_name, "Hacked Name")
        self.assertNotEqual(self.author.bio, "hacked bio")
        self.assertNotEqual(self.author.github, "intruderGH")

    def test_author_can_edit_profile(self):
        """As an author, I want to be able to edit my profile: name, description, picture, and GitHub."""
        edit_url = reverse("authors:edit_profile", args=[self.serial])
        resp = self.client.get(edit_url)

        self.assertEqual(resp.status_code, 200)

    def test_logged_out_cant_edit(self):
        """As an author, I want to be able to edit my profile: name, description, picture, and GitHub."""
        self.client.logout()
        edit_url = reverse("authors:edit_profile", args=[self.serial])
        resp = self.client.get(edit_url)

        self.assertEqual(resp.status_code, 302)

    def test_profile_displays_author_info(self):
        """As an author, I want my profile page to show my public entries (most recent first), so they can decide if they want to follow me."""
        self.author.display_name = "Tester"
        self.author.bio = "testing"
        self.author.profile_image = "https://example.com/me.png"
        self.author.github = "https://github.com/tester"
        self.author.save()

        prof_url = reverse("authors:author_profile", args=[self.serial])
        resp = self.client.get(prof_url)
        html = resp.content.decode()

        self.assertIn("Tester", html)
        self.assertIn("testing", html)
        self.assertIn("https://example.com/me.png", html)
        self.assertIn("https://github.com/tester", html)

    def test_edit_profile_form_fields(self):
        """As an author, I want to be able to edit my profile: name, description, picture, and GitHub."""
        edit_url = reverse("authors:edit_profile", args=[self.serial])
        resp = self.client.get(edit_url)
        html = resp.content.decode()

        self.assertIn("name=\"display_name\"", html)
        self.assertIn("name=\"bio\"", html)
        self.assertIn("name=\"profile_image\"", html)
        self.assertIn("name=\"github\"", html)
    
    def test_changing_username_keeps_profile_url_valid(self):
        """As an author, I want to be able to edit my profile: name, description, picture, and GitHub."""
        prof_url = reverse("authors:author_profile", args=[self.serial])

        resp1 = self.client.get(prof_url)
        self.assertEqual(resp1.status_code, 200)

        self.user.username = "newusername"
        self.user.save()

        resp2 = self.client.get(prof_url)
        self.assertEqual(resp2.status_code, 200)

    def test_profile_page_with_no_entries(self):
        """As an author, I want a public page with my profile information, so that I can link people to it."""
        prof_url = reverse("authors:author_profile", args=[self.serial])
        resp = self.client.get(prof_url)
        self.assertEqual(resp.status_code, 200)
    
    def test_edit_profile_invalid_data_shows_errors(self):
        """As an author, I want to be able to edit my profile: name, description, picture, and GitHub."""
        edit_url = reverse("authors:edit_profile", args=[self.serial])

        resp = self.client.post(edit_url, {
            "display_name": "ValidName",
            "bio": "short bio",
            "profile_image": "not-a-url",
            "github": "%%%bad$$$",
        })

        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode().lower()

        self.assertIn("error", html)
        self.assertIn("invalid", html)

        self.assertIn("not-a-url", html)
        self.assertIn("%%%bad$$$", html)

    @override_settings(LOCAL_API_ROOT="https://example.com/api")
    def test_local_author_host_uses_setting(self):
        user = User.objects.create_user(username="second", password="pw")
        author = Author.objects.create(user=user, display_name="Second")
        self.assertEqual(author.host, "https://example.com/api/")
        expect_url = f"https://example.com/api/authors/{author.id}"
        self.assertEqual(author.url, expect_url)

    @override_settings(LOCAL_API_ROOT="https://example.com/api")
    def test_remote_author_host_preserved(self):
        author = Author.objects.create(
            display_name="Remote",
            host="http://remote/api/",
            url="http://remote/api/authors/abc",
        )
        self.assertEqual(author.host, "http://remote/api/")
        self.assertEqual(author.url, "http://remote/api/authors/abc")

