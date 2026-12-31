def set_user_active(user, is_active):
    """Allow or block login for a user."""
    user.is_active = is_active
    user.save()
