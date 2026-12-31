from django.shortcuts import redirect

ALLOWED = {'accounts:change_password', 'accounts:logout'}


class PasswordChangeRequiredMiddleware:
    """Keep users with a temporary password on the change password page."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view, args, kwargs):
        user = request.user
        if user.is_authenticated and user.must_change_password and request.resolver_match.view_name not in ALLOWED:
            return redirect('accounts:change_password')
        return None
