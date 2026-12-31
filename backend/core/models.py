from django.db import models


class YearlyCounter(models.Model):
    """One row per code prefix and year, shared by all application processes."""

    stem = models.CharField(primary_key=True, max_length=20)
    last_number = models.PositiveBigIntegerField()

    def __str__(self):
        return f'{self.stem}-{self.last_number:04d}'
