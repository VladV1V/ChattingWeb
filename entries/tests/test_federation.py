import uuid
from unittest.mock import Mock, patch
from django.test import TestCase
from django.utils import timezone
from django.contrib.auth.models import User
from authors.models import Author, RemoteNode
from entries.models import Entry
from entries.constants import PUBLIC, DELETED
from social.models import Follow, EntryDelivery
from entries.views import push_entry_to_followers
from social import services as svc


def make_local_author(username="local", password="pw"):
    user = User.objects.create_user(username=username, password=password)
    author = Author.objects.create(user=user, display_name=username, host="http://testserver/api")
    return user, author


def make_remote_author(name="remote"):
    return Author.objects.create(display_name=name, host="http://remote/api", user=None)


class EntryDeliveryTests(TestCase):
    def setUp(self):
        self.user, self.local_author = make_local_author()
        self.remote_author = make_remote_author()
        RemoteNode.objects.create(url="http://remote", username="node", password="secret", is_active=True, display_name="Remote")
        Follow.objects.create(from_author=self.remote_author, to_author=self.local_author, status="approved")
        self.entry = Entry.objects.create(author=self.local_author, title="post", content="body", visibility=PUBLIC)

    @patch("entries.views.send_to_remote_inbox", return_value=True)
    def test_resend_to_history(self, send_mock):
        push_entry_to_followers(self.entry)
        self.assertEqual(send_mock.call_count, 1)
        self.assertEqual(EntryDelivery.objects.filter(entry=self.entry, recipient=self.remote_author).count(), 1)
        send_mock.reset_mock()
        Follow.objects.filter(from_author=self.remote_author, to_author=self.local_author).delete()
        self.entry.title = "updated"
        self.entry.save()
        push_entry_to_followers(self.entry)
        self.assertEqual(send_mock.call_count, 1)
        send_mock.reset_mock()
        self.entry.is_deleted = True
        self.entry.visibility = DELETED
        self.entry.save()
        push_entry_to_followers(self.entry)
        self.assertEqual(send_mock.call_count, 1)
        delivery = EntryDelivery.objects.get(entry=self.entry, recipient=self.remote_author)
        self.assertEqual(delivery.last_visibility, DELETED)


class RemoteFollowTests(TestCase):
    def setUp(self):
        self.user, self.local_author = make_local_author()
        RemoteNode.objects.create(url="http://remote", username="node", password="secret", is_active=True, display_name="Remote")

    @patch("social.services.send_to_remote_inbox", return_value=True)
    @patch("social.services.requests.get")
    def test_follow_remote_author_fetches_entries(self, mock_get, send_mock):
        remote_author = make_remote_author()
        entry_id = f"{remote_author.host}/authors/{remote_author.id}/entries/{uuid.uuid4()}"
        payload = {
            "id": entry_id,
            "author": {
                "id": remote_author.url,
                "displayName": remote_author.display_name,
                "host": remote_author.host,
                "url": remote_author.url,
                "github": "",
                "profileImage": "",
            },
            "title": "Remote Post",
            "summary": "Remote Post",
            "description": "",
            "content": "body",
            "contentType": "text/plain",
            "visibility": "PUBLIC",
            "published": timezone.now().isoformat(),
            "updated": timezone.now().isoformat(),
            "source": entry_id,
            "origin": entry_id,
        }
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"type": "entries", "items": [payload]}
        mock_get.return_value = response
        svc.follow(self.local_author, remote_author)
        follow = Follow.objects.get(from_author=self.local_author, to_author=remote_author)
        self.assertEqual(follow.status, "approved")
        self.assertTrue(Entry.objects.filter(fqid=entry_id).exists())

    @patch("social.services.send_to_remote_inbox", return_value=True)
    @patch("social.services.requests.get")
    def test_follow_remote_author_uses_url_serial(self, mock_get, send_mock):
        remote_author = make_remote_author()
        remote_uuid = uuid.uuid4()
        remote_author.url = f"{remote_author.host}/authors/{remote_uuid}"
        remote_author.save(update_fields=["url"])
        entry_id = f"{remote_author.host}/authors/{remote_uuid}/entries/{uuid.uuid4()}"
        payload = {
            "id": entry_id,
            "author": {
                "id": str(remote_author.url),
                "displayName": remote_author.display_name,
                "host": remote_author.host,
                "url": remote_author.url,
                "github": "",
                "profileImage": "",
            },
            "title": "Remote Post",
            "summary": "Remote Post",
            "description": "",
            "content": "body",
            "contentType": "text/plain",
            "visibility": "PUBLIC",
            "published": timezone.now().isoformat(),
            "updated": timezone.now().isoformat(),
            "source": entry_id,
            "origin": entry_id,
        }
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"type": "entries", "items": [payload]}
        mock_get.return_value = response

        svc.follow(self.local_author, remote_author)

        called_url = mock_get.call_args[0][0]
        self.assertIn(str(remote_uuid), called_url)
        self.assertTrue(Entry.objects.filter(fqid=entry_id).exists())

