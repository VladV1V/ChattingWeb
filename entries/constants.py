# entries/constants.py
PUBLIC   = "PUBLIC"
FRIENDS  = "FRIENDS"
UNLISTED = "UNLISTED"
DELETED  = "DELETED"

VISIBILITY_CHOICES = [
    (PUBLIC, "Public"),
    (FRIENDS, "Friends"),
    (UNLISTED, "Unlisted"),
    (DELETED, "Deleted"),
]

# Default for Part 1 text posts.
DEFAULT_CONTENT_TYPE = "text/plain"
