from django.contrib.auth import get_user_model
from django.db.models import Q

User = get_user_model()


def active_users():
    return User.objects.filter(is_active=True).order_by('first_name', 'username')


def search_users(search='', role='', status='', active=''):
    """Users for the admin list, newest first. Empty filters are ignored."""
    queryset = User.objects.all().order_by('-created_at')
    if search:
        queryset = queryset.filter(
            Q(username__icontains=search)
            | Q(email__icontains=search)
            | Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
        )
    if role:
        queryset = queryset.filter(role=role)
    if status:
        queryset = queryset.filter(status=status)
    if active in ('active', 'inactive'):
        queryset = queryset.filter(is_active=active == 'active')
    return queryset
