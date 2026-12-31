from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.core.exceptions import PermissionDenied

from apps.accounts.selectors.users import find_user
from apps.accounts.services.sign_in import is_limited


class EmailBackend(ModelBackend):
    """Sign in with an email or a username, until the account's end date.

    Django also asks this backend for the user of every request, so an expired account is signed out at once.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or password is None:
            return None
        if request is not None and is_limited(request, username):
            raise PermissionDenied  # stops the other backends too

        user = find_user(username)
        if user is None:
            # Take as long as for a real account, so the time does not reveal which exist.
            get_user_model()().set_password(password)
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None

    def user_can_authenticate(self, user):
        return super().user_can_authenticate(user) and not user.has_expired
