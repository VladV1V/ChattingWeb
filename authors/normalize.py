from urllib.parse import urlparse
import uuid

# This code was revised using ChatGPT5, "how do I ensure the JSON other groups send will be compatiable with our current models?",Accessed 20-11-2025

def canonical_url(url):
    if not url:
        return None

    u = url.strip().rstrip("/")

    
    parts = u.split("/")
    uuid_candidate = None
    for part in parts:
        try:
            uuid.UUID(part)
            uuid_candidate = part
            break
        except:
            pass

    if not uuid_candidate:
        return u + "/"
    try:
        p = urlparse(u)
        base = f"{p.scheme}://{p.netloc}"
        return f"{base}/api/authors/{uuid_candidate}/"
    except:
        return u + "/"




def normalize_inbound_author(data):
    if not data:
        return None

    raw_author_id = (
        data.get("id")
        or data.get("fqid")
        or data.get("url")
        or data.get("web")
        or data.get("profile")
        or (
            f"{data.get('host')}authors/{data.get('uuid')}"
            if data.get("uuid") and data.get("host")
            else None
        )
    )

    # Canonicalize the ID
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

    # Canonicalize display URL
    author_url = canonical_url(
        data.get("url")
        or data.get("id")
        or data.get("web")
        or author_id
    )

    return {
        "id": author_id,
        "url": author_url,
        "host": host,
        "displayName": (
            data.get("displayName")
            or data.get("display_name")
            or data.get("username")
            or data.get("name")
            or "Unknown"
        ),
        "profileImage": (
            data.get("profileImage")
            or data.get("profile_image")
            or data.get("profile_picture")
            or data.get("image")
            or ""
        ),
        "github": data.get("github") or "",
        "bio": data.get("bio") or data.get("about") or data.get("description") or "",
    }


def normalize_inbound_post(data):
    author = normalize_inbound_author(
        data.get("author") or data.get("actor") or data.get("owner") or {}
    )

    raw_id = (
        data.get("id")
        or data.get("url")
        or data.get("fqid")
        or data.get("source")
        or data.get("origin")
    )

    entry_id = raw_id

    if entry_id and not entry_id.startswith("http"):
        if author:
            host = (author.get("host") or "").rstrip("/")
            author_uuid = author["id"].rstrip("/").split("/")[-1]
            entry_id = f"{host}/authors/{author_uuid}/entries/{entry_id}/"

    return {
        "id": entry_id,
        "title": data.get("title") or data.get("summary") or "Untitled",
        "content": data.get("content") or data.get("text") or data.get("comment") or "",
        "contentType": data.get("contentType") or data.get("content_type") or "text/plain",
        "description": data.get("description", ""),
        "summary": data.get("summary") or "",
        "visibility": data.get("visibility", "PUBLIC"),
        "published": data.get("published") or data.get("updated"),
        "origin": data.get("origin") or entry_id,
        "source": data.get("source") or entry_id,
        "image": data.get("image") or None,
        "author": author,
    }
