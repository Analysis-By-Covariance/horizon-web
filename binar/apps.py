from django.apps import AppConfig
from django.db.models.signals import post_migrate


class BinarConfig(AppConfig):
    name = "binar"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        from . import signals  # noqa: F401
        from .roles import create_role_groups

        post_migrate.connect(create_role_groups, sender=self, dispatch_uid="binar.create_role_groups")
