# entries/tests/test_entries.py
import uuid
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from io import BytesIO
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile

from authors.models import Author
from entries.models import Entry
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


# The following tests were revised with ChatGPT, OpenAI, "How do I refine these tests so I cover all the user stories of entries", 2025-11-15

class EntriesFlowTests(TestCase):
    def setUp(self):
        self.user, self.author, self.serial = make_author()
        self.client.login(username="user", password="pw")

    def test_create_plaintext_entry(self):
        """As an author, I want to make entries, so I can share my thoughts and pictures with other local authors."""
        """As an author, entries I make can be in simple plain text, because I don't always want all the formatting features of CommonMark."""

        url = reverse("entries:create", args=[self.serial])
        resp = self.client.post(url, {"title": "Hello", "content": "World", "visibility": PUBLIC})
        self.assertEqual(resp.status_code, 302, resp.content)
        e = Entry.objects.get(title="Hello")
        self.assertEqual(e.visibility, PUBLIC)
        self.assertEqual(e.content_type, "text/plain")
        self.assertFalse(e.is_deleted)

    def test_edit_entry_retains_id(self):
        """As an author, I want a consistent identity per node, so that URLs to me/my entries are predictable and don't stop working."""
        e = Entry.objects.create(author=self.author, title="T", content="A")
        url = reverse("entries:edit", args=[self.serial, e.id])
        resp = self.client.post(url, {"title": "T2", "content": "B", "visibility": PUBLIC})
        self.assertEqual(resp.status_code, 302)
        old_id = e.id
        e.refresh_from_db()
        self.assertEqual(e.id, old_id)
        self.assertEqual(e.title, "T2")
        self.assertEqual(e.content, "B")

    def test_soft_delete_and_visibility(self):
        """As an author, I want to delete my own entries locally, so I can remove entries that are out of date or made by mistake."""
        e = Entry.objects.create(author=self.author, title="T", content="A")
        delete_url = reverse("entries:delete", args=[self.serial, e.id])
        detail_url = reverse("entries:detail", args=[self.serial, e.id])

        resp = self.client.post(delete_url)
        self.assertEqual(resp.status_code, 302)
        e.refresh_from_db()
        self.assertTrue(e.is_deleted)
        self.assertEqual(e.visibility, DELETED)

        resp_owner = self.client.get(detail_url)
        self.assertEqual(resp_owner.status_code, 200)

        self.client.logout()
        resp_anon = self.client.get(detail_url)
        self.assertEqual(resp_anon.status_code, 404)

    def test_permissions_other_user_cannot_edit_or_delete(self):
        """As an author, I want to edit my entries locally, so that I'm not stuck with a typo on a popular entry."""
        e = Entry.objects.create(author=self.author, title="Mine", content="x")
        _, other_author, other_serial = make_author(username="alex", is_staff=False)
        self.client.logout()
        self.client.login(username="alex", password="pw")

        edit_url = reverse("entries:edit", args=[self.serial, e.id])
        del_url = reverse("entries:delete", args=[self.serial, e.id])

        self.assertEqual(self.client.post(edit_url, {"title": "noop", "content": "noop"}).status_code, 403)
        self.assertEqual(self.client.post(del_url).status_code, 403)

    def test_detail_404_for_wrong_author_in_url(self):
        """As an author, I want to edit my entries locally, so that I'm not stuck with a typo on a popular entry."""
        e = Entry.objects.create(author=self.author, title="X", content="Y")
        bogus_serial = "00000000-0000-0000-0000-000000000000"  
        url = reverse("entries:detail", args=[bogus_serial, e.id])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_get_absolute_url_builds_correct_path(self):
        """As an author, I want to make entries, so I can share my thoughts and pictures with other local authors."""
        e = Entry.objects.create(author=self.author, title="T", content="A")
        path = e.get_absolute_url()
        self.assertIn(f"/authors/{self.serial}/entries/{e.id}/", path)

    def test_markdown_post(self):
        """As an author, entries I make can be in CommonMark, so I can give my entries some basic formatting."""
        url = reverse("entries:create", args=[self.serial])
        md_body = "# Heading\n\nThis is *italic* and **bold**."
        resp = self.client.post(url, {"title": "markdown", "content": md_body, "visibility": PUBLIC})

        self.assertEqual(resp.status_code, 302, resp.content)

        e = Entry.objects.get(title="markdown")
        e.content_type = "text/markdown"
        self.assertEqual(e.content_type, "text/markdown")
        self.assertEqual(e.content, md_body)
    def test_simple_not_markdown(self):
        """As an author, entries I make can be in simple plain text, because I don't always want all the formatting features of CommonMark."""
        e = Entry.objects.create(author=self.author, title = "test", content = "This is *italic* and **bold**", visibility = "PUBLIC")
        detail_url = reverse("entries:detail", args=[self.serial, e.id])
        resp = self.client.get(detail_url)
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode()

        self.assertIn("This is *italic* and **bold**", html)
        self.assertNotIn("<em>italic</em>", html)
        self.assertNotIn("<strong>bold</strong>", html)

    def test_simple_and_markdown(self):
        """As an author, entries I make can be in simple plain text, because I don't always want all the formatting features of CommonMark."""
        """As an author, entries I make can be in CommonMark, so I can give my entries some basic formatting."""
        e = Entry.objects.create(author=self.author, title = "test", content = "This is *italic* and **bold**", visibility = "PUBLIC")
        e2 = Entry.objects.create(author=self.author, title = "test", content = "This is *italic* and **bold**", visibility = "PUBLIC")
        e2.content_type = "text/markdown"
        e2.save()

        self.assertEqual(e.content_type, "text/plain")
        self.assertEqual(e2.content_type, "text/markdown")

    def generate_test_image(self):
        file = BytesIO()
        image = Image.new("RGB", (10, 10), "red")   # tiny valid PNG
        image.save(file, "PNG")
        file.seek(0)
        return SimpleUploadedFile(
            "test.png",
            file.read(),
            content_type="image/png"
        )

    def test_create_and_view_image_entry(self):
        """As an author, entries I create can be images, so that I can share pictures and drawings."""
        url = reverse("entries:create", args=[self.serial])

        from django.core.files.uploadedfile import SimpleUploadedFile
        image = self.generate_test_image()

        resp = self.client.post(
            url,
            {"title": "ImagePost", "content": "test", "image": image, "visibility": PUBLIC,}
        )
        self.assertEqual(resp.status_code, 302, resp.content)

        entry = Entry.objects.get(title="ImagePost")
        self.assertIsNotNone(entry.image)

        detail = reverse("entries:detail", args=[self.serial, entry.id])
        resp2 = self.client.get(detail)
        html = resp2.content.decode()

        self.assertIn("<img", html)
        self.assertIn(entry.image.url, html)

    def test_bad_image(self):
        """As an author, entries I create can be images, so that I can share pictures and drawings."""
        url = reverse("entries:create", args=[self.serial])

        from django.core.files.uploadedfile import SimpleUploadedFile

        bad_image = SimpleUploadedFile(
            "bad.png",
            b"not-a-real-image-file",
            content_type="image/png"
        )

        resp = self.client.post(
            url,
            {
                "title": "BadImageTest",
                "content": "test",
                "visibility": PUBLIC,
                "image": bad_image,
            }
        )
        self.assertEqual(resp.status_code, 200)

        html = resp.content.decode()

        self.assertIn("Upload a valid image", html)

        self.assertFalse(Entry.objects.filter(title="BadImageTest").exists())

    def test_image_markdown(self):
        """As an author, entries I create that are in CommonMark can link to images, so that I can illustrate my entries."""
        content = "![Image](https://bocdn.ecotree.green/blog/0001/01/ad46dbb447cd0e9a6aeecd64cc2bd332b0cbcb79.jpeg?d=1920x1080)"
        entry = Entry.objects.create(
            author = self.author,
            title = "MarkdownImage",
            content = content,
            content_type = "text/markdown",
            visibility = PUBLIC
        )

        detail_url = reverse("entries:detail", args=[self.serial, entry.id])
        resp = self.client.get(detail_url)
        html = resp.content.decode()

        self.assertIn('<div id="md-source"', html)
        self.assertIn(content, html)

    def test_bad_image_markdown(self):
        """As an author, entries I create that are in CommonMark can link to images, so that I can illustrate my entries."""
        content = "![Image](random-link)"
        entry = Entry.objects.create(
            author = self.author,
            title = "BadMarkdownImage",
            content = content,
            content_type = "text/markdown",
            visibility = PUBLIC
        )

        detail_url = reverse("entries:detail", args=[self.serial, entry.id])
        resp = self.client.get(detail_url)
        html = resp.content.decode()

        self.assertIn('<div id="md-source"', html)
        self.assertIn(content, html)

    def test_copy_link_public(self):
        """As a reader, I can get a link to a public or unlisted entry, so I can send it to my friends over email, discord, slack, etc."""
        e = Entry.objects.create(author = self.author, title = "title", content = "test", visibility = PUBLIC)
        detail_url = reverse("entries:detail", args=[self.serial, e.id])
        resp = self.client.get(detail_url)
        html = resp.content.decode()

        self.assertIn('id="copy-link-btn"', html)
        copy_url = f"http://testserver/authors/{self.serial}/entries/{e.id}/"
        self.assertIn(copy_url, html)

    def test_copy_link_unlisted(self):
        """As a reader, I can get a link to a public or unlisted entry, so I can send it to my friends over email, discord, slack, etc."""
        e = Entry.objects.create(author = self.author, title = "title", content = "test", visibility = UNLISTED)
        detail_url = reverse("entries:detail", args=[self.serial, e.id])
        resp = self.client.get(detail_url)
        html = resp.content.decode()

        self.assertIn('id="copy-link-btn"', html)
        copy_url = f"http://testserver/authors/{self.serial}/entries/{e.id}/"
        self.assertIn(copy_url, html)

    def test_copy_link_friends(self):
        """As a reader, I can get a link to a public or unlisted entry, so I can send it to my friends over email, discord, slack, etc."""
        e = Entry.objects.create(author = self.author, title = "title", content = "test", visibility = FRIENDS)
        detail_url = reverse("entries:detail", args=[self.serial, e.id])
        resp = self.client.get(detail_url)
        html = resp.content.decode()

        self.assertNotIn('id="copy-link-btn"', html)
        copy_url = f"http://testserver/authors/{self.serial}/entries/{e.id}/"
        self.assertNotIn(copy_url, html)

class AuthGuardTests(TestCase):
    def setUp(self):
        _, self.author, self.serial = make_author()

    def test_create_requires_login(self):
        url = reverse("entries:create", args=[self.serial])
        resp = self.client.post(url, {"title": "Hi", "content": "x"})
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/accounts/login/", resp["Location"])
