"""Emails with a link to choose a password: invitations and forgotten passwords.

A link works once and for 24 hours. It also stops working when the password or email changes.
"""

import logging
import smtplib
from datetime import timedelta
from threading import Thread

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core.mail import EmailMessage
from django.db import transaction
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from apps.accounts.selectors.users import active_users
from apps.audit.selectors import count_recent
from apps.audit.services import record
from core.middleware.origin import current_origin

from .users import get_for_change

User = get_user_model()
logger = logging.getLogger(__name__)

WINDOW = timedelta(minutes=15)
ACCOUNT_LIMIT = 3
ADDRESS_LIMIT = 20


def _message(user):
    invited = not user.has_usable_password()
    uid, token = urlsafe_base64_encode(force_bytes(user.pk)), default_token_generator.make_token(user)
    context = {
        'user': user,
        'product_name': settings.PRODUCT_NAME,
        'site_url': settings.SITE_URL,
        'link': settings.SITE_URL + reverse('accounts:choose_password', args=[uid, token]),
    }
    body = render_to_string(f'accounts/email/{"invitation" if invited else "password_link"}.txt', context)
    subject = f'Your account in {settings.PRODUCT_NAME}' if invited else f'New password for {settings.PRODUCT_NAME}'
    return EmailMessage(subject, body, to=[user.email])


def send_password_link(*, actor, user_id):
    """Email a link on behalf of an administrator. The present password keeps working until a new one is chosen."""
    with transaction.atomic():
        user = get_for_change(actor, user_id)
    if not settings.EMAIL_ENABLED:
        raise ValidationError('Email is not set up on this server.')
    if not active_users().filter(pk=user.pk).exclude(email='').exists():
        raise ValidationError('Only an active user with an email address can get a link.')
    try:
        _message(user).send()  # outside the transaction: a slow server must not keep the user locked
    except (OSError, smtplib.SMTPException) as error:
        logger.exception('Password link not sent')
        raise ValidationError('The email could not be sent. Check the mail server settings.') from error
    record(actor, 'user.link_sent', user, label=user.username)
    return user


def _send_quietly(message):
    try:
        message.send()
    except (OSError, smtplib.SMTPException):
        logger.exception('Password link not sent')


def _in_background(function, *args):
    Thread(target=function, args=args).start()


@transaction.atomic
def request_password_link(email):
    """Email a link to someone who forgot their password.

    Tells the caller nothing, so that nobody can find out who has an account. The email leaves in the
    background, because waiting for the mail server would show it too.
    """
    user = active_users().filter(email__iexact=email).first() if settings.EMAIL_ENABLED and email else None
    if user is None:
        return
    since, (address, _) = timezone.now() - WINDOW, current_origin()
    if count_recent('user.link_requested', since, record_id=str(user.pk)) >= ACCOUNT_LIMIT:
        return
    if address and count_recent('user.link_requested', since, ip_address=address) >= ADDRESS_LIMIT:
        return
    record(None, 'user.link_requested', user, label=user.username)
    message = _message(user)
    transaction.on_commit(lambda: _in_background(_send_quietly, message))
