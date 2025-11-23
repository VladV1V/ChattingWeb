from urllib.parse import urlparse



# This code was revised using ChatGPT5, "how do I ensure the JSON other groups send will be compatiable with our current models?",Accessed 20-11-2025
from urllib.parse import urlparse

def normalize_inbound_author(data):
    if not data:
        return None
    
    author_id = (
        data.get("id")
        or data.get("url")
        or data.get("web")
        or (
            f"{data.get('host')}authors/{data.get('uuid')}"
            if data.get("uuid") and data.get("host")
            else None
        )
    )

    if author_id:
        author_id = author_id.rstrip("/") + "/"

 
    host = data.get("host")
    if not host and author_id:
        try:
            p = urlparse(author_id)
            host = f"{p.scheme}://{p.netloc}/"
        except Exception:
            host = ""
    else:
        host = host.rstrip("/") + "/" if host else ""

    author_url = data.get("url") or data.get("id") or author_id
    if author_url:
        author_url = author_url.rstrip("/") + "/"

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

