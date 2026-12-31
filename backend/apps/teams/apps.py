from django.apps import AppConfig


class TeamsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.teams'

    def ready(self):
        from apps.accounts.extensions import new_user_sections

        from .forms import NewUserTeamsForm

        new_user_sections.append(NewUserTeamsForm)
