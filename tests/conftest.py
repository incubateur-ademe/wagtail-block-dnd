import json
import os

import pytest

from django.contrib.auth import get_user_model
from django.urls import reverse
from wagtail.coreutils import get_supported_content_language_variant
from wagtail.models import Locale, Page


# Playwright keeps an event loop running in the thread of the tests.
os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"


class Editor:
    """The edit form of a page, driven with a real mouse."""

    def __init__(self, page, live_server, instance):
        self.page = page
        self.instance = instance
        page.goto(
            live_server.url + reverse("wagtailadmin_pages:edit", args=[instance.pk])
        )
        page.wait_for_selector("[data-streamfield-child]")

    def block(self, block_id):
        return self.page.locator(f'[data-contentpath="{block_id}"]')

    def container(self, *path):
        """The sequence of blocks at a content path, e.g. ("body", "some-id", "columns")."""
        selector = " ".join(f'[data-contentpath="{name}"]' for name in path)
        return self.page.locator(
            f"{selector} :is([data-streamfield-stream-container], [data-streamfield-list-container])"
        ).first

    def grab(self, block_id):
        handle = self.block(block_id).locator("[data-streamfield-action=DRAG]").first
        handle.scroll_into_view_if_needed()
        handle.hover()
        self.page.mouse.down()
        box = handle.bounding_box()
        self.x, self.y = box["x"] + 12, box["y"] + 12
        self.page.mouse.move(self.x, self.y, steps=4)
        self.page.wait_for_selector(".sortable-ghost")

    def ghost_position(self, container):
        """Index of the dragged block in a sequence, or None if it is not there."""
        return container.evaluate(
            """element => {
                const index = [...element.children]
                    .filter((e) => e.matches("[data-streamfield-child]:not([aria-hidden])"))
                    .findIndex((e) => e.matches(".sortable-ghost"));
                return index < 0 ? null : index;
            }"""
        )

    def hover(self, container, index):
        """Move the dragged block over the place it would take, as a person would: the blocks
        make room on the way, so aim again until it is there."""
        for _ in range(12):
            if self.ghost_position(container) == index:
                # The blocks may still make room: check that it stays there.
                self.page.wait_for_timeout(250)
                self.page.mouse.move(self.x, self.y)
                self.page.wait_for_timeout(100)
                if self.ghost_position(container) == index:
                    return True
            others = container.locator(
                "> [data-streamfield-child]:not([aria-hidden]):not(.sortable-ghost)"
            )
            count = others.count()
            aim = others.nth(min(index, count - 1)) if count else container
            aim.evaluate("element => element.scrollIntoView({ block: 'center' })")
            if count == 0:
                box = container.bounding_box()
                y = box["y"] + box["height"] / 2
            elif index < count:
                box = others.nth(index).bounding_box()
                y = box["y"] + 4
            else:
                box = others.nth(count - 1).bounding_box()
                y = box["y"] + box["height"] - 4
            x = box["x"] + box["width"] / 2
            self.page.mouse.move(x, y, steps=5)
            self.page.mouse.move(x + 1, y)
            self.x, self.y = x + 2, y
            self.page.wait_for_timeout(250)  # Sortable's animation
        return self.ghost_position(container) == index

    def is_drop_zone(self, container):
        """Whether a sequence is shown as accepting the dragged block."""
        return "c-sf-drop-zone" in (container.get_attribute("class") or "")

    def drop(self):
        self.page.mouse.up()
        self.page.wait_for_selector(".sortable-ghost", state="detached")

    def drag(self, block_id, container, index):
        self.grab(block_id)
        assert self.hover(container, index)
        self.drop()

    def save(self):
        """Save a draft and return the page as it was saved."""
        with self.page.expect_navigation():
            self.page.locator("#page-edit-form").evaluate("form => form.submit()")
        page = type(self.instance).objects.get(pk=self.instance.pk)
        return page.get_latest_revision_as_object()


@pytest.fixture
def open_editor(page, live_server, client, settings):
    settings.STORAGES = {
        **settings.STORAGES,
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
    problems = []
    page.on("pageerror", lambda error: problems.append(error.stack))

    def block_network(route):
        if route.request.url.startswith((live_server.url, "data:", "blob:")):
            route.continue_()
        else:
            problems.append(f"request to {route.request.url}")
            route.abort()

    page.route("**/*", block_network)
    page.set_viewport_size({"width": 1400, "height": 2600})

    user = get_user_model().objects.create_superuser("admin", "admin@example.com", "x")
    client.force_login(user)
    page.context.add_cookies(
        [
            {
                "name": "sessionid",
                "value": client.cookies["sessionid"].value,
                "url": live_server.url,
            }
        ]
    )

    def open_editor(model, **fields):
        # Transactional tests start without the data of the migrations.
        Locale.objects.get_or_create(
            language_code=get_supported_content_language_variant(settings.LANGUAGE_CODE)
        )
        root = Page.get_first_root_node() or Page.add_root(title="Root", slug="root")
        streams = {
            name: json.dumps(value) if isinstance(value, list) else value
            for name, value in fields.items()
        }
        instance = root.add_child(
            instance=model(title="Article", slug="article", **streams)
        )
        instance.save_revision()
        editor = Editor(page, live_server, instance)
        editor.problems = problems
        return editor

    yield open_editor
    assert problems == []
