from django.db import models


class DailySnapshot(models.Model):
    date = models.DateField()
    # Preserve historic identifiers after a team is removed, without blocking its removal.
    team = models.ForeignKey('teams.Team', null=True, on_delete=models.DO_NOTHING, db_constraint=False)
    severity = models.CharField(max_length=20)
    open_count = models.PositiveIntegerField(default=0)
    overdue_count = models.PositiveIntegerField(default=0)
    new_count = models.PositiveIntegerField(default=0)
    verified_count = models.PositiveIntegerField(default=0)
    accepted_count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['date', 'team', 'severity'], nulls_distinct=False, name='daily_scope_severity'
            )
        ]

    def __str__(self):
        return f'{self.date} / {self.team_id or "all"} / {self.severity}'
