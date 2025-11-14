import uuid
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from authors.models import Author, RemoteNode
from entries.models import Entry
from social.models import Follow, Comment, Like
from unittest.mock import patch, Mock

def make_author(username, password="pw"):
    user = User.objects.create_user(username=username, password=password)
    author = Author.objects.create(user=user, display_name=username, host="http://testserver/", is_approved=True)
    return user, author

class TestSocialIntegration(TestCase):
    def setUp(self):
        # Create two authors/users
        self.userA, self.authorA = make_author("kmiao")
        self.userB, self.authorB = make_author("bob")
        # Create an entry by kmiao
        self.entry = Entry.objects.create(author=self.authorA, title="Test Entry", content="Test", visibility="FRIENDS")
        self.entry_id = self.entry.id

    def test_follow_flow_and_friending(self):
        # kmiao follows bob
        self.client.login(username="kmiao", password="pw")
        follow_url = reverse("social:follow-request", args=[str(self.authorA.id), str(self.authorB.id)])
        resp = self.client.post(follow_url)
        code = resp.status_code
        print("test follow resp", code, resp.status_code, resp.get("Location"))
        self.assertEqual(code, 200)
        self.client.logout()

        # bob approves kmiao
        self.client.login(username="bob", password="pw")
        follow_obj = Follow.objects.get(from_author=self.authorA, to_author=self.authorB)
        approve_url = reverse("social:approve-follow", args=[str(self.authorB.id), follow_obj.id])
        resp = self.client.post(approve_url)
        self.assertEqual(resp.status_code, 200)
        self.client.logout()

        # bob follows kmiao
        self.client.login(username="bob", password="pw")
        follow_url = reverse("social:follow-request", args=[str(self.authorB.id), str(self.authorA.id)])
        resp = self.client.post(follow_url)
        self.assertEqual(resp.status_code, 200)
        self.client.logout()

        # kmiao approves bob
        self.client.login(username="kmiao", password="pw")
        follow_obj = Follow.objects.get(from_author=self.authorB, to_author=self.authorA)
        approve_url = reverse("social:approve-follow", args=[str(self.authorA.id), follow_obj.id])
        resp = self.client.post(approve_url)
        self.assertEqual(resp.status_code, 200)

        # Now, mutual friendship is established
        from social.services import is_friend
        self.assertTrue(is_friend(self.authorA, self.authorB))
        self.assertTrue(is_friend(self.authorB, self.authorA))

    @patch("authors.utils.requests.post")
    def test_remote_follow_request_outbound(self, mock_post):
        mock_post.return_value = Mock(status_code=202)
        remote_author = Author.objects.create(
            display_name="remote",
            host="http://remote.test/api/",
            url=f"http://remote.test/api/authors/{uuid.uuid4()}",
            is_approved=True,
        )
        RemoteNode.objects.create(
            url="http://remote.test/api",
            username="nodeuser",
            password="nodepass",
            display_name="Remote Node",
        )

        self.client.login(username="kmiao", password="pw")
        follow_url = reverse("social:follow-request", args=[str(self.authorA.id), str(remote_author.id)])
        resp = self.client.post(follow_url)
        self.assertEqual(resp.status_code, 200)

        mock_post.assert_called_once()
        call_args = mock_post.call_args
        inbox_url = call_args[0][0]
        payload = call_args[1]["json"]
        self.assertIn("/authors/", inbox_url)
        self.assertEqual(payload["type"], "follow")
        self.assertEqual(payload["object"]["id"], remote_author.url)

    @patch("authors.utils.requests.post")
    def test_remote_entry_push(self, mock_post):
        mock_post.return_value = Mock(status_code=202)
        RemoteNode.objects.create(
            url="http://remote.test/api",
            username="nodeuser",
            password="nodepass",
            display_name="Remote Node",
        )
        remote_author = Author.objects.create(
            display_name="remote",
            host="http://remote.test/api/",
            url=f"http://remote.test/api/authors/{uuid.uuid4()}",
            is_approved=True,
        )
        Follow.objects.create(from_author=remote_author, to_author=self.authorA, status="approved")

        entry = Entry.objects.create(
            author=self.authorA,
            title="Remote Push Test",
            content="hello",
            visibility="PUBLIC"
        )

        from entries.views import push_entry_to_followers
        push_entry_to_followers(entry)

        mock_post.assert_called_once()
        payload = mock_post.call_args[1]["json"]
        self.assertEqual(payload["type"], "entry")
        self.assertEqual(payload["title"], "Remote Push Test")

    def test_comment_on_entry_permissions(self):
        # As anonymous, cannot comment
        url = reverse("social:create_entry_comment", args=[str(self.authorA.id), self.entry_id])
        resp = self.client.post(url, {"comment": "Should fail"})
        self.assertIn(resp.status_code, [302, 403])  # Redirect to login or forbidden

        # Not friends: bob tries to comment, should fail
        self.client.login(username="bob", password="pw")
        resp = self.client.post(url, {"comment": "Hi, not friends yet!"})
        self.assertIn(resp.status_code, [302, 403])
        self.client.logout()

        # Become friends
        self.client.login(username="kmiao", password="pw")
        self.client.post(reverse("social:follow-request", args=[str(self.authorA.id), str(self.authorB.id)]))
        self.client.logout()
        self.client.login(username="bob", password="pw")
        self.client.post(reverse("social:approve-follow", args=[str(self.authorB.id), Follow.objects.get(from_author=self.authorA, to_author=self.authorB).id]))
        self.client.post(reverse("social:follow-request", args=[str(self.authorB.id), str(self.authorA.id)]))
        self.client.logout()
        self.client.login(username="kmiao", password="pw")
        self.client.post(reverse("social:approve-follow", args=[str(self.authorA.id), Follow.objects.get(from_author=self.authorB, to_author=self.authorA).id]))
        self.client.logout()

        # Now bob is a friend, should be able to comment
        self.client.login(username="bob", password="pw")
        resp = self.client.post(url, {"comment": "Hello as friend"})
        self.assertIn(resp.status_code, [201, 302])  # 201 for AJAX, 302 for redirect
        # Check comment created (use FQID)
        entry_fqid = "http://testserver" + self.entry.get_absolute_url()
        comments = Comment.objects.filter(entry=entry_fqid)
        self.assertEqual(comments.count(), 1)
        self.assertEqual(comments[0].comment, "Hello as friend")

    def test_like_entry_permissions_and_who_liked(self):
        # Like as anonymous should fail
        url = reverse("social:create_entry_like", args=[str(self.authorA.id), self.entry_id])
        resp = self.client.post(url)
        self.assertIn(resp.status_code, [302, 403])

        # bob is not yet a friend, should fail
        self.client.login(username="bob", password="pw")
        resp = self.client.post(url)
        self.assertIn(resp.status_code, [302, 403])
        self.client.logout()

        # Become friends (repeat steps)
        self.client.login(username="kmiao", password="pw")
        self.client.post(reverse("social:follow-request", args=[str(self.authorA.id), str(self.authorB.id)]))
        self.client.logout()
        self.client.login(username="bob", password="pw")
        self.client.post(reverse("social:approve-follow", args=[str(self.authorB.id), Follow.objects.get(from_author=self.authorA, to_author=self.authorB).id]))
        self.client.post(reverse("social:follow-request", args=[str(self.authorB.id), str(self.authorA.id)]))
        self.client.logout()
        self.client.login(username="kmiao", password="pw")
        self.client.post(reverse("social:approve-follow", args=[str(self.authorA.id), Follow.objects.get(from_author=self.authorB, to_author=self.authorA).id]))
        self.client.logout()

        # bob likes the entry
        self.client.login(username="bob", password="pw")
        resp = self.client.post(url)
        self.assertIn(resp.status_code, [201, 302])  # 201 for AJAX, 302 for redirect
        # Liking again returns already liked
        resp2 = self.client.post(url)
        self.assertIn(resp2.status_code, [200, 302])  # 200 for AJAX, 302 for redirect
        if resp2.status_code == 200:
            self.assertIn(b"Already liked", resp2.content)

        # Check Like object exists (use FQID)
        entry_fqid = "http://testserver" + self.entry.get_absolute_url()
        likes = Like.objects.filter(object=entry_fqid)
        self.assertEqual(likes.count(), 1)
        self.assertEqual(likes[0].author, self.authorB)

        # "Who liked my entry" API
        like_list_url = reverse("social:entry-likes", args=[str(self.authorA.id), self.entry_id])
        resp = self.client.get(like_list_url)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("likes", data)
        self.assertTrue(any(like["author"] == self.authorB.url for like in data["likes"]))
