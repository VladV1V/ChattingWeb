import requests
from requests.auth import HTTPBasicAuth

from authors.utils import get_remote_node_for_url


def sync_author_with_remote(author):

    host = author.host
    if not host:
        return False

    remote_node = get_remote_node_for_url(host)
    if not remote_node:
        # We don't know this node, can't update.
        return False

    # Prepare the URL
    # If the author.url is the ID, use that.
    target_url = author.url

    try:
        # ATTEMPT 1: Authenticated Request
        response = requests.get(
            target_url,
            auth=HTTPBasicAuth(remote_node.username, remote_node.password),
            headers={'Accept': 'application/json'},
            timeout=5  # Short timeout so page loads don't hang forever
        )

        # ATTEMPT 2: Anonymous Retry for nodes which dont require auth
        if response.status_code == 403:
            response = requests.get(
                target_url,
                headers={'Accept': 'application/json'},
                timeout=5
            )

        if response.status_code == 200:
            data = response.json()

            author.display_name = data.get('displayName', author.display_name)
            author.github = data.get('github', author.github)
            author.profile_image = data.get('profileImage', author.profile_image)
            author.bio = data.get('bio', author.bio)

            author.save()
            return True

    except Exception as e:
        print(f"Failed to sync remote author {author.display_name}: {e}")
        return False

    return False