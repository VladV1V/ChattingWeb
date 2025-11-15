import requests
from entries.models import Entry
from authors.models import Author
from django.utils import timezone


def FormatMessage(event):
    """Make short text for the entry content."""
    event_type = event.get("type", "UnknownEvent")
    repo_name = event.get("repo", {}).get("name", "unknown repo")
    username = event.get("actor", {}).get("login", "someone")

    if event_type == "PushEvent":
        payload = event.get("payload", {})
        commit_count = payload.get("distinct_size", 0)
        return f"{username} pushed {commit_count} commit(s) to {repo_name}"
    elif event_type == "CreateEvent":
        ref_type = event.get("payload", {}).get("ref_type", "repository")
        return f"{username} created a new {ref_type}: {repo_name}"
    elif event_type == "ForkEvent":
        return f"{username} forked {repo_name}"
    elif event_type == "PullRequestEvent":
        action = event.get("payload", {}).get("action", "opened")
        return f"{username} {action} a pull request in {repo_name}"
    else:
        return f"{username} did {event_type} on {repo_name}"


def SyncUser(author):
    """
    Fetch GitHub public events for one author.
    Create new entries for any new GitHub events not already stored.
    """
    if not author.github:
        return

    username = author.github.rstrip("/").split("/")[-1]
    url = f"https://api.github.com/users/{username}/events/public"

    response = requests.get(url)
    if response.status_code != 200:
        print(f"[GitHub Sync] Failed for {username}: {response.status_code}")
        return

    events = response.json()

    for event in events:
        event_id = event["id"]
        if Entry.objects.filter(source_id=event_id).exists():
            continue 

        Entry.objects.create(
            author=author,
            title=f"GitHub: {event['type']}",
            content=FormatMessage(event),
            visibility="PUBLIC",
            source_id=event_id,
            published_at=timezone.now(),
        )

    print(f"[GitHub Sync] Updated for {username}")


def SyncLoop():
    """Run GitHub sync for all users with a GitHub link."""
    authors = Author.objects.exclude(github__isnull=True).exclude(github__exact="")
    print(f"[GitHub Sync] Running for {authors.count()} authors.")

    for author in authors:
        try:
            SyncUser(author)
        except Exception as e:
            print(f"[GitHub Sync] Error for {author.display_name}: {e}")
