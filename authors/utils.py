def build_author_fqid(request, author_uuid):
    # e.g., http://localhost:8001/api/authors/abc123
    base = request.build_absolute_uri('/api/authors/')
    return f"{base}{author_uuid}"