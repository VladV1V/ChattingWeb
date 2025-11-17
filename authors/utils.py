import requests
from requests.auth import HTTPBasicAuth
from authors.models import RemoteNode
from urllib.parse import urlparse, urljoin
from entries.models import Entry
from django.utils import timezone
from django.utils.dateparse import parse_datetime


def _normalize_api_root(host: str) -> str:
    if not host:
        return ""
    host = host.rstrip("/")
    if host.endswith("/api"):
        return host
    return f"{host}/api"


def get_author_api_root(author) -> str:
    host = getattr(author, "host", "") or ""
    return _normalize_api_root(host)


def get_author_serial(author) -> str:
    author_url = (getattr(author, "url", "") or "").strip()
    if author_url:
        path = urlparse(author_url).path.rstrip("/")
        if path:
            segment = path.split("/")[-1]
            if segment:
                return segment
    return str(author.id)


def get_frontend_root(api_root: str) -> str:
    if not api_root:
        return ""
    if api_root.endswith("/api"):
        return api_root[:-4]
    return api_root


def _netloc_aliases(netloc: str) -> list:
    if not netloc:
        return []
    lower = netloc.lower()
    aliases = {lower}
    if "localhost" in lower:
        aliases.add(lower.replace("localhost", "127.0.0.1"))
    if "127.0.0.1" in lower:
        aliases.add(lower.replace("127.0.0.1", "localhost"))
    return list(aliases)


def get_remote_node_for_url(url):
    """Find a RemoteNode whose URL is a prefix of the given URL."""
    if not url:
        return None
    
    nodes = RemoteNode.objects.filter(is_active=True).order_by('-url') 
    for node in nodes:
        node_url = node.url.rstrip('/')
        check_url = url.rstrip('/')
        if check_url.startswith(node_url):
            print(f"[GET_REMOTE_NODE] Matched {node.display_name} ({node_url}) for {url}")
            return node
    
    print(f"[GET_REMOTE_NODE] No node found for {url}")
    return None


def send_to_remote_inbox(inbox_url, payload):
    remote_node = get_remote_node_for_url(inbox_url)
    if not remote_node:
        print(f"[SEND_REMOTE] No remote node configured for {inbox_url}")
        return False

    print(f"[SEND_REMOTE] Using node: {remote_node.display_name} (user: {remote_node.username})")
    print(f"[SEND_REMOTE] Payload type: {payload.get('type')}")
    
    try:
        response = requests.post(
            inbox_url,
            json=payload,
            auth=HTTPBasicAuth(remote_node.username, remote_node.password),
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            timeout=10,
        )
        print(f"[SEND_REMOTE] Response status: {response.status_code}")
        if response.status_code not in (200, 201, 202):
            print(f"[SEND_REMOTE] ERROR: Remote inbox {inbox_url} responded with {response.status_code}")
            print(f"[SEND_REMOTE] Response: {response.text[:500]}")
            return False
        print(f"[SEND_REMOTE] SUCCESS: Notification sent")
        return True
    except requests.RequestException as exc:
        print(f"[SEND_REMOTE] EXCEPTION: Error sending to remote inbox {inbox_url}: {exc}")
        return False


def build_entry_object(entry):
    api_root = get_author_api_root(entry.author)
    frontend_root = get_frontend_root(api_root)

    author_url = entry.author.url or (
        f"{api_root}/authors/{entry.author.id}" if api_root else str(entry.author.id)
    )
    entry_id = entry.fqid or (
        f"{api_root}/authors/{entry.author.id}/entries/{entry.id}"
        if api_root
        else str(entry.id)
    )

    web_url = entry.get_absolute_url()
    if not web_url.startswith("http") and frontend_root:
        web_url = f"{frontend_root}{web_url}"

    image_obj = None
    image_href = entry.image_href
    if image_href:
        if str(image_href).startswith("http"):
            resolved_image_url = image_href
        else:
            base = frontend_root or api_root
            if base:
                resolved_image_url = urljoin(base.rstrip("/") + "/", str(image_href).lstrip("/"))
            else:
                resolved_image_url = image_href
        if resolved_image_url:
            image_obj = {"type": "Image", "url": resolved_image_url}

    payload = {
        "type": "entry",
        "id": entry_id,
        "url": entry_id,
        "source": entry.source or entry_id,
        "origin": entry.origin or entry_id,
        "title": entry.title,
        "summary": entry.summary or entry.title,
        "description": entry.description or "",
        "contentType": entry.content_type,
        "content": entry.content,
        "visibility": entry.visibility,
        "unlisted": str(entry.visibility).upper() == "UNLISTED",
        "published": (entry.published_at or entry.updated_at).isoformat(),
        "updated": entry.updated_at.isoformat(),
        "web": web_url,
        "author": build_author_payload(entry.author),
        "comments": {
            "type": "comments",
            "id": f"{entry_id}/comments",
            "page_number": 1,
            "size": 0,
            "count": 0,
            "src": [],
            "web": f"{web_url}#comments",
        },
        "likes": {
            "type": "likes",
            "id": f"{entry_id}/likes",
            "page_number": 1,
            "size": 0,
            "count": 0,
            "src": [],
            "web": f"{web_url}#likes",
        },
    }

    if image_obj:
        payload["image"] = image_obj

    return payload



def build_like_object(like):
    actor = build_author_payload(like.author)
    return {
        "type": "Like",
        "id": like.id,
        "actor": actor,
        "author": actor,
        "object": like.object,
        "published": like.published.isoformat(),
    }


def build_comment_object(comment):
    payload = {
        "type": "comment",
        "id": comment.id,
        "comment": comment.comment,
        "contentType": comment.content_type,
        "published": comment.published.isoformat(),
        "object": comment.entry,
        "entry": comment.entry,
        "author": build_author_payload(comment.author),
    }
    try:
        comment_id = str(comment.id).rstrip("/")
        payload["likes"] = {
            "type": "likes",
            "id": f"{comment_id}/likes",
        }
    except Exception:
        pass
    return payload


def build_follow_object(follow, summary):
    return {
        "type": "follow",
        "summary": summary,
        "actor": build_author_payload(follow.from_author),
        "object": build_author_payload(follow.to_author),
    }


def build_author_payload(author):
    api_root = get_author_api_root(author)
    author_id = author.url or (f"{api_root}/authors/{author.id}" if api_root else str(author.id))
    web = getattr(author, "web", None)
    if not web:
        web_root = get_frontend_root(api_root)
        if author_id and web_root and author_id.startswith(api_root):
            suffix = author_id[len(api_root):]
            web = f"{web_root}{suffix}"
        else:
            web = author_id.replace("/api/", "/")
    host_field = f"{api_root}/" if api_root else ""
    return {
        "type": "author",
        "id": author_id,
        "host": host_field,
        "displayName": author.display_name,
        "url": author_id,
        "web": web,
        "github": author.github or "",
        "profileImage": author.profile_image or "",
    }

def fetch_remote_posts(author):
    from social import services as social_services

    api_root = get_author_api_root(author)
    author_serial = get_author_serial(author)

    if not api_root:
        return
    url = f"{api_root}/authors/{author_serial}/posts/"
    remote_node = get_remote_node_for_url(url)

    try:
        response = requests.get(
            url,
            headers={"Accept": "application/json"},
            timeout=5,
            auth=HTTPBasicAuth(remote_node.username, remote_node.password) if remote_node else None,
        )

        if response.status_code != 200:
            return

        data = response.json()
        items = data.get("items", [])

        for item in items:
            fqid = item.get("id")
            if not fqid:
                continue

            visibility = item.get("visibility", "PUBLIC")
            is_deleted = str(visibility).upper() == "DELETED"
            title = item.get("title") or item.get("summary") or "Untitled Entry"
            entry, created = Entry.objects.update_or_create(
                fqid=fqid,
                defaults={
                    "author": author,
                    "title": title,
                    "summary": item.get("summary", title),
                    "description": item.get("description", ""),
                    "content": item.get("content", ""),
                    "content_type": item.get("contentType", "text/plain"),
                    "visibility": visibility,
                    "is_deleted": is_deleted,
                    "source": item.get("source", fqid),
                    "origin": item.get("origin", fqid),
                },
            )

            published_str = item.get("published")
            updated_str = item.get("updated")
            published_dt = parse_datetime(published_str) if published_str else None
            updated_dt = parse_datetime(updated_str) if updated_str else None

            published_value = published_dt or entry.published_at or timezone.now()
            updated_value = updated_dt or published_value

            Entry.objects.filter(pk=entry.pk).update(
                published_at=published_value,
                updated_at=updated_value,
            )

            if remote_node:
                try:
                    social_services._pull_remote_likes(entry, remote_node)
                    social_services._pull_remote_comments(entry, remote_node)
                except Exception:
                    pass

    except Exception:
        pass
