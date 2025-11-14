from django.test import TestCase
from django.urls import reverse

from social.tests.tests import make_author


class DebugFollowTest(TestCase):
    def test_follow_status(self):
        user_a, author_a = make_author("debuga")
        user_b, author_b = make_author("debugb")
        logged_in = self.client.login(username="debuga", password="pw")
        resp = self.client.post(reverse("social:follow-request", args=[str(author_a.id), str(author_b.id)]))
        print("debug login", logged_in)
        print("debug response", resp.status_code, resp.get("Location"))

