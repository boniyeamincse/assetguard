from django.db import models
from django.db.models import Q

from .policy import access_to


class ScopedQuerySet(models.QuerySet):
    """Limits records to those a user has a permission for.

    A model says which records belong to a person or a team with two methods that return a ``Q``:
    ``own(user, code)`` and ``of_teams(teams, code)``.
    """

    def allowed(self, user, code):
        access = access_to(user, code)
        if access.everything:
            return self.all()
        if not access:
            return self.none()
        condition = Q(pk__in=[])
        if access.own:
            condition |= self.own(user, code)
        if access.teams:
            condition |= self.of_teams(access.teams, code)
        # A subquery, because joins to members or vulnerabilities would repeat records.
        return self.filter(pk__in=self.model._base_manager.filter(condition).values('pk'))
