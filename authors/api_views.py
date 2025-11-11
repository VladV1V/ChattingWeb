from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
import json
import base64
from authors.models import RemoteNode, Author
from entries.models import Entry


def authenticate_remote_node(request):
    auth_header = request.META.get('HTTP_AUTHORIZATION', '')
    if not auth_header.startswith('Basic '):
        return False
    try:
        encoded = auth_header.split(' ')[1]
        decoded = base64.b64decode(encoded).decode('utf-8')
        username, password = decoded.split(':', 1)
        return RemoteNode.objects.filter(
            username=username,
            password=password,
            is_active=True
        ).exists()
    except Exception:
        return False


# Return author as Json
def author_api_detail(request, author_id):
    # Check authentication
    if not authenticate_remote_node(request):
        return JsonResponse({"error": "Unauthorized"}, status=401)

    author = get_object_or_404(Author, id=author_id)

    author_data = {
        "type": "author",
        "id": author.url,
        "displayName": author.display_name,
        "host": author.host,
        "url": author.url,
        "github": author.github or "",
        "profileImage": author.profile_image or "",
        "bio": author.bio or "",
    }

    return JsonResponse(author_data)

# Posts handling from remote
@csrf_exempt # Asked ChatGpt how to make requests csrf exempt
def inbox_view(request, author_id):
    if request.method != 'POST':
        return JsonResponse({"error": "Only POST allowed"}, status=405)

    # Authenticate the remote node
    if not authenticate_remote_node(request):
        return JsonResponse({"error": "Unauthorized"}, status=401)

    try:
        data = json.loads(request.body)
        object_type = data.get('type')

        if object_type == 'entry':
            # Store the entry in the database
            author_data = data.get('author', {})

            # Get or create the remote author
            remote_author, _ = Author.objects.get_or_create(
                url=author_data['id'],
                defaults={
                    'display_name': author_data.get('displayName', 'Unknown'),
                    'host': author_data.get('host', ''),
                    'github': author_data.get('github', ''),
                    'profile_image': author_data.get('profileImage', ''),
                }
            )



        elif object_type == 'follow':
            return "TODO:"


        return JsonResponse({"message": "Received"}, status=200)
    except Exception as e:
        print(f"Error processing inbox: {e}")
        import traceback
        traceback.print_exc()
        return JsonResponse({"error": str(e)}, status=400)
