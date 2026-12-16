"""The test project with the published Sites Conformes, for `just test-sites-conformes`."""

from wagtail_block_dnd.test.settings import *  # noqa: F403
from wagtail_block_dnd.test.settings import INSTALLED_APPS, TEMPLATES


ROOT_URLCONF = "wagtail_block_dnd.test.sites_conformes_urls"
LANGUAGE_CODE = "fr"
INSTALLED_APPS = [
    "wagtail_block_dnd",
    "sites_conformes",
    "dsfr",
    "sites_conformes.customimages",
    "sites_conformes.blog",
    "sites_conformes.core",
    "sites_conformes.events",
    "sites_conformes.forms",
    "sites_conformes.menus",
    "sites_conformes.proconnect",
    "wagtail.contrib.forms",
    "wagtail.contrib.redirects",
    "wagtail.contrib.routable_page",
    "wagtail.contrib.settings",
    "wagtail.embeds",
    "wagtail_honeypot",
    "wagtailmenus",
    "wagtailmarkdown",
    "django_filters",
    "django.contrib.humanize",
    "django.contrib.sitemaps",
    *[app for app in INSTALLED_APPS if not app.startswith("wagtail_block_dnd")],
]
TEMPLATES[0]["OPTIONS"]["context_processors"] += [
    "wagtail.contrib.settings.context_processors.settings",
    "wagtailmenus.context_processors.wagtailmenus",
]
WAGTAILIMAGES_IMAGE_MODEL = "sites_conformes_customimages.CustomImage"
PROCONNECT_ACTIVATED = False
HOST_URL = "localhost"
HOST_PROTO = "http"
