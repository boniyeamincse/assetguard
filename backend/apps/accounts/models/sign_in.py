from django.db import models


class SignInFailure(models.Model):
    """One failed sign-in, kept only while it counts towards the limit."""

    account = models.CharField(max_length=64)  # keyed hash: people type passwords here by mistake
    address = models.GenericIPAddressField(null=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def __str__(self):
        return f'{self.address} at {self.created_at}'
