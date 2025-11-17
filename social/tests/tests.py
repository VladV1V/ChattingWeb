import uuid
from unittest.mock import patch
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from authors.models import Author
from entries.models import Entry
from social.models import Follow, Comment, Like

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
        """As an author, I want to follow local authors, so that I can see their entries. """
        # kmiao follows bob
        self.client.login(username="kmiao", password="pw")
        follow_url = reverse("social:follow-request", args=[str(self.authorA.id), str(self.authorB.id)])
        resp = self.client.post(follow_url)
        self.assertEqual(resp.status_code, 200)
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

    def test_deny_one_follow_request(self):
        """As an author, I want to be able to approve or deny other authors following me, so that I don't get followed by people I don't like."""
        # kmiao follows bob
        self.client.login(username="kmiao", password="pw")
        follow_url = reverse("social:follow-request", args=[str(self.authorA.id), str(self.authorB.id)])
        resp = self.client.post(follow_url)
        self.assertEqual(resp.status_code, 200)
        self.client.logout()

        # bob denies kmiao
        self.client.login(username="bob", password="pw")
        follow_obj = Follow.objects.get(from_author=self.authorA, to_author=self.authorB)
        deny_url = reverse("social:deny-follow", args=[str(self.authorB.id), follow_obj.id])
        resp = self.client.post(deny_url)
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

        # Now, not friends because only 1 is following
        from social.services import is_friend
        self.assertFalse(is_friend(self.authorA, self.authorB))
        self.assertFalse(is_friend(self.authorB, self.authorA))

    def test_deny_both_follow_request(self):
        """As an author, I want to be able to approve or deny other authors following me, so that I don't get followed by people I don't like."""
        # kmiao follows bob
        self.client.login(username="kmiao", password="pw")
        follow_url = reverse("social:follow-request", args=[str(self.authorA.id), str(self.authorB.id)])
        resp = self.client.post(follow_url)
        self.assertEqual(resp.status_code, 200)
        self.client.logout()

        # bob denies kmiao
        self.client.login(username="bob", password="pw")
        follow_obj = Follow.objects.get(from_author=self.authorA, to_author=self.authorB)
        deny_url = reverse("social:deny-follow", args=[str(self.authorB.id), follow_obj.id])
        resp = self.client.post(deny_url)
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
        deny_url = reverse("social:deny-follow", args=[str(self.authorA.id), follow_obj.id])
        resp = self.client.post(deny_url)
        self.assertEqual(resp.status_code, 200)

        # Now, not friends because only 1 is following
        from social.services import is_friend
        self.assertFalse(is_friend(self.authorA, self.authorB))
        self.assertFalse(is_friend(self.authorB, self.authorA))

    def test_cannot_deny_other_follow_request(self):
        """As an author, I want to be able to approve or deny other authors following me, so that I don't get followed by people I don't like."""
        self.client.login(username="kmiao", password="pw")
        follow_url = reverse("social:follow-request", args=[str(self.authorA.id), str(self.authorB.id)])
        resp = self.client.post(follow_url)
        self.assertEqual(resp.status_code, 200)
        self.client.logout()

        # bob denies kmiao
        self.client.login(username="kmiao", password="pw")
        follow_obj = Follow.objects.get(from_author=self.authorA, to_author=self.authorB)
        deny_url = reverse("social:deny-follow", args=[str(self.authorB.id), follow_obj.id])
        resp = self.client.post(deny_url)
        self.assertEqual(resp.status_code, 403)

    def test_follow_request_visible(self):
        """As an author, I want to know if I have "follow requests," so I can approve them."""
        self.client.login(username="kmiao", password="pw")
        follow_url = reverse("social:follow-request", args=[str(self.authorA.id), str(self.authorB.id)])
        resp = self.client.post(follow_url)
        self.assertEqual(resp.status_code, 200)
        self.client.logout()

        self.client.login(username="bob", password="pw")
        request_url = reverse("social:follow-requests-list", args=[str(self.authorB.id)])
        resp = self.client.get(request_url)
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode()

        self.assertIn("Follow Requests", html)
        self.assertIn("kmiao", html)
        self.assertIn("Approve", html)
        self.assertIn("Deny", html)

    def test_checking_other_follow_reqeust(self):
        """As an author, I want to know if I have "follow requests," so I can approve them."""
        self.client.login(username="kmiao", password="pw")
        follow_url = reverse("social:follow-request", args=[str(self.authorA.id), str(self.authorB.id)])
        resp = self.client.post(follow_url)
        self.assertEqual(resp.status_code, 200)
        self.client.logout()

        self.client.login(username="bob", password="pw")
        request_url = reverse("social:follow-requests-list", args=[str(self.authorA.id)])
        resp = self.client.get(request_url)
        self.assertEqual(resp.status_code, 403)

    def test_unfollowing_someone(self):
        """As an author, I want to unfollow authors I am following, so that I don't have to see their entries anymore."""
        # kmiao follows bob
        self.client.login(username="kmiao", password="pw")
        follow_url = reverse("social:follow-request", args=[str(self.authorA.id), str(self.authorB.id)])
        resp = self.client.post(follow_url)
        self.assertEqual(resp.status_code, 200)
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

        self.client.login(username="kmiao", password="pw")
        unfollow_url = reverse("social:unfollow", args=[str(self.authorA.id), str(self.authorB.id)])
        resp = self.client.post(unfollow_url)
        self.assertEqual(resp.status_code, 204)
        self.client.logout()

        self.assertFalse(is_friend(self.authorA, self.authorB))
        self.assertFalse(is_friend(self.authorB, self.authorA))

    def test_unfollow_when_not_following(self):
        """As an author, I want to unfollow authors I am following, so that I don't have to see their entries anymore."""
        self.client.login(username="kmiao", password="pw")
        unfollow_url = reverse("social:unfollow", args=[str(self.authorA.id), str(self.authorB.id)])
        resp = self.client.post(unfollow_url)
        self.assertEqual(resp.status_code, 400)

    def test_node_knows_who_follows_me_and_who_I_follow(self):
        """As an author, my node will know about my followers, who I am following, and my friends, so that I don't have to keep track of it myself."""
        # kmiao follows bob
        self.client.login(username="kmiao", password="pw")
        follow_url = reverse("social:follow-request", args=[str(self.authorA.id), str(self.authorB.id)])
        resp = self.client.post(follow_url)
        self.assertEqual(resp.status_code, 200)
        self.client.logout()

        # bob approves kmiao
        self.client.login(username="bob", password="pw")
        follow_obj = Follow.objects.get(from_author=self.authorA, to_author=self.authorB)
        approve_url = reverse("social:approve-follow", args=[str(self.authorB.id), follow_obj.id])
        resp = self.client.post(approve_url)
        self.assertEqual(resp.status_code, 200)
        self.client.logout()

        from social.services import is_following
        self.assertTrue(is_following(self.authorA, self.authorB))

    def test_node_update_after_change(self):
        """As an author, my node will know about my followers, who I am following, and my friends, so that I don't have to keep track of it myself."""
        # kmiao follows bob
        self.client.login(username="kmiao", password="pw")
        follow_url = reverse("social:follow-request", args=[str(self.authorA.id), str(self.authorB.id)])
        resp = self.client.post(follow_url)
        self.assertEqual(resp.status_code, 200)
        self.client.logout()

        # bob approves kmiao
        self.client.login(username="bob", password="pw")
        follow_obj = Follow.objects.get(from_author=self.authorA, to_author=self.authorB)
        approve_url = reverse("social:approve-follow", args=[str(self.authorB.id), follow_obj.id])
        resp = self.client.post(approve_url)
        self.assertEqual(resp.status_code, 200)
        self.client.logout()

        from social.services import is_following
        self.assertTrue(is_following(self.authorA, self.authorB))

        self.client.login(username="kmiao", password="pw")
        unfollow_url = reverse("social:unfollow", args=[str(self.authorA.id), str(self.authorB.id)])
        resp = self.client.post(unfollow_url)
        self.assertEqual(resp.status_code, 204)
        self.client.logout()

        self.assertFalse(is_following(self.authorA, self.authorB))

    def test_comment_on_entry_permissions(self):
        """ As an author, I want to comment on entries that I can access, so I can make a witty reply."""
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
        entry_fqid = self.entry.fqid
        comments = Comment.objects.filter(entry=entry_fqid)
        self.assertEqual(comments.count(), 1)
        self.assertEqual(comments[0].comment, "Hello as friend")

    def test_like_entry_permissions_and_who_liked(self):
        """As an author, I want to like entries that I can access, so I can show my appreciation."""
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
        entry_fqid = self.entry.fqid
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

    def test_like_on_public_entry(self):
        """As an author, I want to like entries that I can access, so I can show my appreciation."""
        entry = Entry.objects.create(
            author=self.authorA,
            title="public",
            content="x",
            visibility="public"
        )

        url = reverse("social:create_entry_like", args=[str(self.authorA.id), entry.id])
        resp = self.client.post(url)
        self.assertIn(resp.status_code, [302, 403])

    def test_like_on_comment(self):
        """- As an author, I want to like comments that I can access, so I can show my appreciation."""
        entry = Entry.objects.create(
            author=self.authorA,
            title="friends",
            content="x",
            visibility="FRIENDS"
        )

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

        self.client.login(username="bob", password="pw")
        comment_url = reverse("social:create_entry_comment",args=[str(self.authorA.id), entry.id])
        resp = self.client.post(comment_url, {"comment": "hello"})
        self.assertEqual(resp.status_code, 302)
        self.client.logout()

        comment = Comment.objects.get(comment="hello")
        like_url = reverse("social:create_comment_like", args=[comment.id])
        resp = self.client.post(like_url)
        self.assertEqual(resp.status_code, 302)

        self.client.login(username="bob", password="pw")
        resp = self.client.post(like_url)
        self.assertEqual(resp.status_code, 302)

        resp2 = self.client.post(like_url)
        self.assertEqual(resp2.status_code, 302)

    def test_see_likes_with_link(self):
        """As an author, when someone sends me a public entry I want to see the likes, so I can tell if it's good or not."""
        """As an author, comments on my friends-only entries are visible only to my friends and the comment's author."""
        entry = Entry.objects.create(
            author=self.authorA,
            title="public",
            content="x",
            visibility="public"
        )

        self.client.login(username="bob", password="pw")
        url = reverse("social:create_entry_like", args=[str(self.authorA.id), entry.id])
        resp = self.client.post(url)
        self.assertIn(resp.status_code, [302, 403])

        like_list_url = reverse("social:entry-likes", args=[str(self.authorA.id), entry.id])
        resp = self.client.get(like_list_url)
        self.assertEqual(resp.status_code, 200)

        self.client.logout()
        resp2 = self.client.get(like_list_url)
        self.assertEqual(resp2.status_code, 302)

    @patch("social.services._notify_like")
    def test_like_remote_entry_notifies_origin(self, notify_like):
        remote_author = Author.objects.create(
            display_name="Remote",
            host="https://remote/api",
            url=f"https://remote/api/authors/{uuid.uuid4()}",
            user=None,
            is_approved=True,
        )
        remote_entry_fqid = f"https://remote/api/authors/{remote_author.id}/entries/{uuid.uuid4()}"
        remote_entry = Entry.objects.create(
            author=remote_author,
            title="Remote Entry",
            content="body",
            visibility="PUBLIC",
            fqid=remote_entry_fqid,
        )

        self.client.login(username="bob", password="pw")
        like_url = reverse("social:create_entry_like", args=[str(remote_author.id), remote_entry.id])
        resp = self.client.post(like_url)
        self.assertIn(resp.status_code, [201, 302])

        like = Like.objects.get(author=self.authorB, object=remote_entry_fqid)
        notify_like.assert_called_once()
        self.assertEqual(notify_like.call_args[0][0].object, remote_entry_fqid)
        self.assertEqual(like.object, remote_entry_fqid)

    @patch("social.services._notify_comment")
    def test_comment_remote_entry_notifies_origin(self, notify_comment):
        remote_author = Author.objects.create(
            display_name="Remote",
            host="https://remote/api",
            url=f"https://remote/api/authors/{uuid.uuid4()}",
            user=None,
            is_approved=True,
        )
        remote_entry_fqid = f"https://remote/api/authors/{remote_author.id}/entries/{uuid.uuid4()}"
        remote_entry = Entry.objects.create(
            author=remote_author,
            title="Remote Entry",
            content="body",
            visibility="PUBLIC",
            fqid=remote_entry_fqid,
        )

        self.client.login(username="bob", password="pw")
        comment_url = reverse("social:create_entry_comment", args=[str(remote_author.id), remote_entry.id])
        resp = self.client.post(comment_url, {"comment": "Great post"})
        self.assertIn(resp.status_code, [201, 302])

        comment = Comment.objects.get(author=self.authorB, entry=remote_entry_fqid)
        notify_comment.assert_called_once()
        self.assertEqual(notify_comment.call_args[0][0].entry, remote_entry_fqid)
        self.assertEqual(comment.entry, remote_entry_fqid)

    @patch("social.services.requests.get")
    def test_pull_remote_likes_syncs_correctly(self, mock_get):
        from unittest.mock import Mock
        from authors.models import RemoteNode
        
        node = RemoteNode.objects.create(
            url="https://remote/api",
            username="node",
            password="secret",
            is_active=True,
            display_name="Remote"
        )
        
        remote_author = Author.objects.create(
            display_name="Remote Author",
            host="https://remote/api",
            url=f"https://remote/api/authors/{uuid.uuid4()}",
            user=None,
            is_approved=True,
        )
        remote_entry_fqid = f"https://remote/api/authors/{remote_author.id}/entries/{uuid.uuid4()}"
        remote_entry = Entry.objects.create(
            author=remote_author,
            title="Remote Entry",
            content="body",
            visibility="PUBLIC",
            fqid=remote_entry_fqid,
        )
        
        # Mock the likes response
        liker_id = str(uuid.uuid4())
        likes_response = Mock()
        likes_response.status_code = 200
        likes_response.json.return_value = {
            "type": "likes",
            "items": [
                {
                    "type": "like",
                    "id": f"https://remote/api/likes/{uuid.uuid4()}",
                    "author": {
                        "type": "author",
                        "id": f"https://remote/api/authors/{liker_id}",
                        "displayName": "Remote Liker",
                        "host": "https://remote/api",
                        "url": f"https://remote/api/authors/{liker_id}",
                    },
                    "object": remote_entry_fqid,
                    "published": "2025-01-01T00:00:00Z",
                }
            ]
        }
        mock_get.return_value = likes_response
        
        # Pull remote likes
        from social.services import _pull_remote_likes
        _pull_remote_likes(remote_entry, node)
        
        # Verify like was stored
        likes = Like.objects.filter(object=remote_entry_fqid)
        self.assertEqual(likes.count(), 1)
        self.assertEqual(likes[0].author.display_name, "Remote Liker")
        
    @patch("social.services.requests.get")
    def test_pull_remote_comments_syncs_correctly(self, mock_get):
        from unittest.mock import Mock
        from authors.models import RemoteNode
        
        node = RemoteNode.objects.create(
            url="https://remote/api",
            username="node",
            password="secret",
            is_active=True,
            display_name="Remote"
        )
        
        remote_author = Author.objects.create(
            display_name="Remote Author",
            host="https://remote/api",
            url=f"https://remote/api/authors/{uuid.uuid4()}",
            user=None,
            is_approved=True,
        )
        remote_entry_fqid = f"https://remote/api/authors/{remote_author.id}/entries/{uuid.uuid4()}"
        remote_entry = Entry.objects.create(
            author=remote_author,
            title="Remote Entry",
            content="body",
            visibility="PUBLIC",
            fqid=remote_entry_fqid,
        )
        
        commenter_id = str(uuid.uuid4())
        comments_response = Mock()
        comments_response.status_code = 200
        comments_response.json.return_value = {
            "type": "comments",
            "items": [
                {
                    "type": "comment",
                    "id": f"https://remote/api/comments/{uuid.uuid4()}",
                    "author": {
                        "type": "author",
                        "id": f"https://remote/api/authors/{commenter_id}",
                        "displayName": "Remote Commenter",
                        "host": "https://remote/api",
                        "url": f"https://remote/api/authors/{commenter_id}",
                    },
                    "comment": "Great post!",
                    "contentType": "text/plain",
                    "published": "2025-01-01T00:00:00Z",
                    "entry": remote_entry_fqid,
                }
            ]
        }
        mock_get.return_value = comments_response

        from social.services import _pull_remote_comments
        _pull_remote_comments(remote_entry, node)

        comments = Comment.objects.filter(entry=remote_entry_fqid)
        self.assertEqual(comments.count(), 1)
        self.assertEqual(comments[0].comment, "Great post!")
        self.assertEqual(comments[0].author.display_name, "Remote Commenter")
