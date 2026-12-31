from django.apps import AppConfig


class ScansConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.scans'

    def ready(self):
        from apps.targets.signals import approval_ended

        from .services import cancel_scans_of

        approval_ended.connect(cancel_scans_of)
