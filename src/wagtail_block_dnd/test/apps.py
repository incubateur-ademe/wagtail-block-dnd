from django.apps import AppConfig


class TestAppConfig(AppConfig):
    label = "dnd_test"
    name = "wagtail_block_dnd.test"
    default_auto_field = "django.db.models.BigAutoField"
