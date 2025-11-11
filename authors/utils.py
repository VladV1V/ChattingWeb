import requests
from requests.auth import HTTPBasicAuth
from authors.models import RemoteNode
from urllib.parse import urlparse

# Find matching remote instance based on instance in admin panel
def get_remote_node_for_url(url):
    parsed = urlparse(url)
    node_base = f"{parsed.scheme}://{parsed.netloc}"

    try:
        return RemoteNode.objects.get(
            url__startswith=node_base,
            is_active=True
        )
    except RemoteNode.DoesNotExist:
        return None


# Send entry, like, comment, follow to remote inbox TODO: Doesnt work yet
def send_to_remote_inbox(inbox_url, data_object):
    remote_node = get_remote_node_for_url(inbox_url)

    if not remote_node:
        # This is a local author
        return False

    try:
        response = requests.post(
            inbox_url,
            json=data_object,
            auth=HTTPBasicAuth(remote_node.username, remote_node.password),
            headers={'Content-Type': 'application/json'},
            timeout=10
        )
        return response.status_code in [200, 201]
    except Exception as e:
        print(f"Error sending to remote inbox {inbox_url}: {e}")
        return False

# Jsonify object for inbox
def build_entry_object(entry):
    entry_url = f"{entry.author.host.rstrip('/')}/authors/{entry.author.id}/entries/{entry.id}"

    return {
        "type": "entry",
        "id": entry_url,
        "title": entry.title,
        "content": entry.content,
        "contentType": entry.content_type,
        "description": getattr(entry, 'description', ''),
        "author": {
            "type": "author",
            "id": entry.author.url,
            "displayName": entry.author.display_name,
            "host": entry.author.host,
            "url": entry.author.url,
            "profileImage": entry.author.profile_image or '',
            "github": entry.author.github or '',
        },
        "visibility": entry.visibility,
        "published": entry.published_at.isoformat() if entry.published_at else '',
        "unlisted": entry.visibility == "UNLISTED",
    }
