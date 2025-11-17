from django.shortcuts import redirect
from django.urls import reverse

class ApprovalRequiredMiddleware:
    """Block unapproved users from accessing the site"""
    
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        allowed_prefixes = (
            '/admin/',
            '/accounts/login/',
            '/accounts/logout/',
            '/accounts/password_reset',
            '/static/',
            '/media/',
        )
        if any(request.path.startswith(p) for p in allowed_prefixes):
            return self.get_response(request)

        try:
            allowed_exact = {
                reverse('authors:signup'),
                reverse('authors:pending_approval'),
                reverse('signup'),
                reverse('entries:stream'),
                reverse('authors:authors_list')
            }
        except Exception:
            allowed_exact = set()

        if request.path in allowed_exact:
            return self.get_response(request)

        # Gate unapproved, non-staff users
        if request.user.is_authenticated:
            if not request.user.is_staff and hasattr(request.user, 'author'):
                if not request.user.author.is_approved:
                    return redirect('authors:pending_approval')

        return self.get_response(request)