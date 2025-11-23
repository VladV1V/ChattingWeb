
from urllib.parse import urlparse

# This code was revised using ChatGPT5, "how do I ensure the JSON other groups send will be compatiable with our current models?",Accessed 20-11-2025

def canonical_url(url):
    if not url:
        return None
    u = url.strip().rstrip("/")

    if "/authors/" in u and "/api/" not in u:
        u = u.replace("/authors/", "/api/authors/")

    return u + "/"


def normalize_inbound_author(data):
    if not data:
        return None

    # Pick the most likely ID
    raw_author_id = (
        data.get("id")
        or data.get("url")
        or data.get("web")
        or (
            f"{data.get('host')}authors/{data.get('uuid')}"
            if data.get("uuid") and data.get("host")
            else None
        )
    )

    # Canonicalize
    author_id = canonical_url(raw_author_id)

    # Normalize host
    host = data.get("host")
    if not host and author_id:
        try:
            p = urlparse(author_id)
            host = f"{p.scheme}://{p.netloc}/"
        except Exception:
            host = ""
    else:
        host = host.rstrip("/") + "/" if host else ""

    # Display URL should also be canonicalized
    author_url = canonical_url(data.get("url") or data.get("id") or author_id)

    return {
        "id": author_id,
        "url": author_url,
        "host": host,
        "displayName": (
            data.get("displayName")
            or data.get("username")
            or data.get("name")
            or "Unknown"
        ),
        "profileImage": (
            data.get("profileImage")
            or data.get("image")
            or ""
        ),
        "github": data.get("github") or "",
        "bio": data.get("bio") or data.get("about") or "",
    }


def normalize_inbound_post(data):
    author = normalize_inbound_author(
        data.get("author") or data.get("actor") or {}
    )

    return {
        "id": data.get("id") or data.get("url"),
        "title": data.get("title") or data.get("summary") or "Untitled",
        "content": data.get("content") or data.get("text") or "",
        "contentType": data.get("contentType") or data.get("content_type") or "text/plain",
        "description": data.get("description", ""),
        "summary": data.get("summary") or "",
        "visibility": data.get("visibility", "PUBLIC"),
        "published": data.get("published") or data.get("date"),
        "origin": data.get("origin") or data.get("id"),
        "source": data.get("source") or data.get("id"),
        "image": data.get("image") or None,
        "author": author,
    }
