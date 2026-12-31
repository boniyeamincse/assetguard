from django.apps import AppConfig


class VulnerabilitiesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.vulnerabilities'

    def ready(self):
        from apps.assets.signals import assets_merged

        from .services.assets import move_to_merged_asset

        assets_merged.connect(move_to_merged_asset)
