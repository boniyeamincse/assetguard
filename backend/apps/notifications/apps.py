from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.notifications'

    def ready(self):
        from core.jobs import job_failed

        from .services import notify_job_failed

        job_failed.connect(notify_job_failed)
