"""Access control shared by all apps. The rules are ACC-1 to ACC-10 in docs/product/rules.md.

``core.permissions.views`` is not imported here: it needs the user model, and the user model needs this package.
"""

from .policy import access_to, can, may_grant, require
from .querysets import ScopedQuerySet

__all__ = ['ScopedQuerySet', 'access_to', 'can', 'may_grant', 'require']
