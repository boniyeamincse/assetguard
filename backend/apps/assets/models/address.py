from datetime import datetime

from django.db import models
from django.db.models import Q

from .asset import Asset


class Address(models.Model):
    """An IP address or hostname that an asset has or had."""

    class Kind(models.TextChoices):
        IP = 'ip', 'IP address'
        HOSTNAME = 'hostname', 'Hostname'

    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name='addresses')
    kind = models.CharField(max_length=10, choices=Kind)
    value = models.CharField(max_length=253)
    # A scan that finds this address updates this asset. A merged asset has several. Other assets may have the same
    # address without it, because many websites can share one IP address.
    identifies = models.BooleanField(default=False)
    is_current = models.BooleanField(default=True)
    # When a scan saw it. Empty for an address that a person entered.
    first_seen = models.DateTimeField(null=True)
    last_seen = models.DateTimeField(null=True)

    class Meta:
        ordering = ['-is_current', '-identifies', 'kind', 'value']
        constraints = [
            models.UniqueConstraint(fields=['asset', 'value'], name='assets_address_unique_value'),
            models.UniqueConstraint(fields=['value'], condition=Q(identifies=True), name='assets_address_one_identity'),
        ]

    def __str__(self):
        return self.value


class Service(models.Model):
    """What answers on one port of an address."""

    class Protocol(models.TextChoices):
        TCP = 'tcp', 'TCP'
        UDP = 'udp', 'UDP'

    address = models.ForeignKey(Address, on_delete=models.CASCADE, related_name='services')
    port = models.PositiveIntegerField()
    protocol = models.CharField(max_length=3, choices=Protocol, default=Protocol.TCP)
    name = models.CharField(max_length=50, blank=True)
    product = models.CharField(max_length=200, blank=True)
    version = models.CharField(max_length=100, blank=True)
    title = models.CharField(max_length=300, blank=True)  # of the first web page
    technologies = models.JSONField(default=list)
    certificate = models.JSONField(null=True)  # see CertificateSeen.details()
    is_open = models.BooleanField(default=True)
    first_seen = models.DateTimeField()
    last_seen = models.DateTimeField()

    class Meta:
        ordering = ['port', 'protocol']
        constraints = [
            models.UniqueConstraint(fields=['address', 'port', 'protocol'], name='assets_service_unique_port'),
            models.CheckConstraint(condition=Q(port__range=(1, 65535)), name='assets_service_port'),
        ]

    def __str__(self):
        return f'{self.port}/{self.protocol}'

    @property
    def certificate_expires(self):
        return datetime.fromisoformat(self.certificate['expires']) if self.certificate else None
