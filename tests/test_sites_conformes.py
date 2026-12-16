"""The same moves in the published Sites Conformes: `just test-sites-conformes`."""

import pytest

from django.apps import apps


if not apps.is_installed("sites_conformes.core"):
    pytest.skip("needs the Sites Conformes settings", allow_module_level=True)

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def open_page(open_editor):
    model = apps.get_model("sites_conformes_core", "ContentPage")
    return lambda **fields: open_editor(model, **fields)


def rich_text(block_type, block_id):
    return {"type": block_type, "id": block_id, "value": f"<p>Texte {block_id}</p>"}


def multicolumns(block_id, *columns):
    return {
        "type": "multicolumns",
        "id": block_id,
        "value": {"title": "Colonnes", "columns": list(columns)},
    }


def card(block_id):
    return {
        "type": "card",
        "id": block_id,
        "value": {"title": "Carte", "heading_tag": "h3"},
    }


def summary(blocks):
    return [(block["type"], block["id"]) for block in blocks]


def expand(editor, *block_ids):
    # The page body starts collapsed.
    for block_id in block_ids:
        editor.block(block_id).locator("[data-panel-toggle]").first.click()


def test_body_paragraph_into_an_adjustable_column(open_page):
    column = {
        "type": "column",
        "id": "col",
        "value": {"width": "6", "content": [rich_text("text", "t1")]},
    }
    editor = open_page(body=[rich_text("paragraph", "p1"), multicolumns("m1", column)])
    expand(editor, "m1")
    editor.drag("p1", editor.container("body", "m1", "columns", "col", "content"), 1)
    (block,) = editor.save().body.get_prep_value()
    content = block["value"]["columns"][0]["value"]["content"]
    assert summary(content) == [("text", "t1"), ("text", "p1")]
    assert "Texte p1" in content[1]["value"]


def test_column_text_to_the_body(open_page):
    editor = open_page(body=[multicolumns("m1", rich_text("text", "t1"))])
    expand(editor, "m1")
    editor.drag("t1", editor.container("body"), 0)
    body = editor.save().body.get_prep_value()
    assert summary(body) == [("paragraph", "t1"), ("multicolumns", "m1")]


def test_vertical_card_between_columns_and_grid(open_page):
    grid = {
        "type": "item_grid",
        "id": "g1",
        "value": {"column_width": "4", "items": [card("c2")]},
    }
    editor = open_page(body=[multicolumns("m1", card("c1")), grid])
    expand(editor, "m1", "g1")
    editor.grab("c1")
    # The card of the body is a horizontal one: another block.
    assert not editor.hover(editor.container("body"), 0)
    assert editor.hover(editor.container("body", "g1", "items"), 1)
    editor.drop()
    columns, grid = editor.save().body.get_prep_value()
    assert columns["value"]["columns"] == []
    assert summary(grid["value"]["items"]) == [("card", "c2"), ("card", "c1")]
    assert grid["value"]["items"][1]["value"]["title"] == "Carte"
