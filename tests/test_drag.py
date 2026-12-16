import json

import pytest

from django.contrib.auth import get_user_model
from wagtail.models import Comment

from wagtail_block_dnd.test.models import ArticlePage


pytestmark = pytest.mark.django_db(transaction=True)


def raw(stream):
    """[(type, id, value)] of a StreamField."""
    return [(b["type"], b["id"], b["value"]) for b in stream.get_prep_value()]


def paragraph(block_id, text="Hello"):
    return {"type": "paragraph", "id": block_id, "value": f"<p>{text}</p>"}


def multicolumns(block_id, *columns):
    return {
        "type": "multicolumns",
        "id": block_id,
        "value": {"title": "Columns", "columns": list(columns)},
    }


def button(block_id, label):
    return {"type": "button", "id": block_id, "value": {"label": label, "url": ""}}


def test_paragraph_into_a_column_becomes_a_text(open_editor):
    text = {"type": "text", "id": "t1", "value": "<p>First</p>"}
    editor = open_editor(
        ArticlePage,
        body=[paragraph("p1", "Moved <b>bold</b>"), multicolumns("m1", text)],
    )
    editor.drag("p1", editor.container("body", "m1", "columns"), 1)
    ((block_type, _, value),) = raw(editor.save().body)
    assert block_type == "multicolumns"
    assert [(b["type"], b["id"]) for b in value["columns"]] == [
        ("text", "t1"),
        ("text", "p1"),
    ]
    assert "Moved <b>bold</b>" in value["columns"][1]["value"]


def test_unsaved_changes_move_with_the_block(open_editor):
    editor = open_editor(ArticlePage, body=[paragraph("p1"), multicolumns("m1")])
    editor.block("p1").locator("[contenteditable=true]").click()
    editor.page.keyboard.press("End")
    editor.page.keyboard.type(" typed")
    editor.drag("p1", editor.container("body", "m1", "columns"), 0)
    ((_, _, value),) = raw(editor.save().body)
    assert "Hello typed" in value["columns"][0]["value"]


def test_out_of_a_column_and_back_to_the_body(open_editor):
    text = {"type": "text", "id": "t1", "value": "<p>Out</p>"}
    editor = open_editor(ArticlePage, body=[multicolumns("m1", text), paragraph("p1")])
    editor.drag("t1", editor.container("body"), 2)
    editor.drag("t1", editor.container("body", "m1", "columns"), 0)
    editor.drag("t1", editor.container("body"), 0)
    assert [(t, i) for t, i, _ in raw(editor.save().body)] == [
        ("paragraph", "t1"),
        ("multicolumns", "m1"),
        ("paragraph", "p1"),
    ]


def test_between_list_and_stream_of_two_fields(open_editor):
    buttons = {
        "type": "buttons",
        "id": "b1",
        "value": {
            "buttons": [
                {"type": "item", "id": "i1", "value": {"label": "A", "url": ""}}
            ]
        },
    }
    editor = open_editor(ArticlePage, hero=[button("h1", "Hero")], body=[buttons])
    hero, items = editor.container("hero"), editor.container("body", "b1", "buttons")

    editor.drag("h1", items, 1)
    editor.drag("i1", hero, 0)
    saved = editor.save()
    assert raw(saved.hero) == [("button", "i1", {"label": "A", "url": ""})]
    ((_, _, value),) = raw(saved.body)
    assert [(b["id"], b["value"]["label"]) for b in value["buttons"]] == [
        ("h1", "Hero")
    ]


def test_incompatible_places_are_refused(open_editor):
    card = {"type": "card", "id": "c1", "value": {"title": "Card", "text": ""}}
    table = {
        "type": "table",
        "id": "n1",
        "value": {
            "columns": [{"type": "number", "heading": "N"}],
            "rows": [{"values": [1]}],
            "caption": "",
        },
    }
    editor = open_editor(ArticlePage, body=[card, table, multicolumns("m1")])
    columns = editor.container("body", "m1", "columns")
    for block_id in ("c1", "n1"):
        editor.grab(block_id)
        assert editor.is_drop_zone(editor.container("body"))
        assert not editor.is_drop_zone(columns)
        assert not editor.hover(columns, 0)
        editor.drop()
        assert not editor.is_drop_zone(editor.container("body"))


def test_names_and_labels_decide_between_blocks_of_the_same_class(open_editor):
    plain = {"type": "plain", "id": "r1", "value": "<p>Plain</p>"}
    editor = open_editor(ArticlePage, body=[plain, multicolumns("m1")])
    columns = editor.container("body", "m1", "columns")
    editor.drag("r1", columns, 0)
    ((_, _, value),) = raw(editor.save().body)
    assert value["columns"][0]["type"] == "plain"

    # The "plain" of the body has fewer formats: it would lose some.
    editor.page.reload()
    editor.page.wait_for_selector("[data-streamfield-child]")
    editor.grab("r1")
    assert not editor.hover(editor.container("body"), 0)
    editor.drop()


def test_label_decides_only_when_no_name_does_and_one_block_has_it(open_editor):
    editor = open_editor(ArticlePage, body=[paragraph("p1")])

    def accepted(*block_defs):
        return editor.page.evaluate(
            """blockDefs => {
                const { StreamBlock } = window.wagtailStreamField.blocks;
                const { isSameType } = Object.getPrototypeOf(StreamBlock.prototype);
                const defs = blockDefs.map(([name, blockClass, label]) => (
                    { name, meta: { blockClass, label } }
                ));
                const sequence = { getBlockGroups: () => [["", defs]] };
                const child = {
                    type: "a", blockDef: { name: "a", meta: { blockClass: "X", label: "L" } },
                };
                return defs
                    .filter((def) => isSameType.call(sequence, child, def))
                    .map(({ name }) => name);
            }""",
            [list(block_def) for block_def in block_defs],
        )

    assert accepted(("b", "X", "L"), ("c", "X", "M")) == ["b"]
    assert accepted(("b", "Y", "L")) == []
    assert accepted(("b", "X", "L"), ("c", "X", "L")) == []
    assert accepted(("a", "X", "M"), ("b", "X", "L")) == ["a"]


def test_too_many_blocks_shows_the_error_of_wagtail(open_editor):
    buttons = {
        "type": "buttons",
        "id": "b1",
        "value": {
            "buttons": [
                {"type": "item", "id": "i1", "value": {"label": "A", "url": ""}}
            ]
        },
    }
    editor = open_editor(ArticlePage, hero=[button("h1", "Hero")], body=[buttons])
    editor.drag("i1", editor.container("hero"), 1)
    error = editor.page.get_by_text("The maximum number of items is 1")
    assert error.is_visible()


@pytest.mark.parametrize(
    ("index", "expected"),
    [(0, ["b", "a", "c"]), (2, ["a", "c", "b"]), (1, ["a", "b", "c"])],
)
def test_reorder_among_siblings(open_editor, index, expected):
    editor = open_editor(ArticlePage, body=[paragraph(i) for i in "abc"])
    editor.drag("b", editor.container("body"), index)
    assert [i for _, i, _ in raw(editor.save().body)] == expected


def test_reorder_after_a_deletion(open_editor):
    editor = open_editor(ArticlePage, body=[paragraph(i) for i in "abcd"])
    editor.block("a").locator("[data-streamfield-action=DELETE]").click()
    editor.page.wait_for_timeout(600)
    editor.drag("b", editor.container("body"), 1)
    assert [i for _, i, _ in raw(editor.save().body)] == ["c", "b", "d"]


def test_collapsed_block_opens_on_hover(open_editor):
    text = {"type": "text", "id": "t1", "value": "<p>Text</p>"}
    editor = open_editor(
        ArticlePage, collapsed=[multicolumns("m1", text), multicolumns("m2")]
    )
    editor.block("m1").locator("[data-panel-toggle]").first.click()
    toggle = editor.block("m2").locator("[data-panel-toggle]").first
    assert toggle.get_attribute("aria-expanded") == "false"
    editor.grab("t1")
    box = editor.block("m2").locator("[data-panel-heading]").first.bounding_box()
    editor.page.mouse.move(box["x"] + 60, box["y"] + 10, steps=5)
    editor.page.mouse.move(
        box["x"] + 61, box["y"] + 10
    )  # a "dragover" after the "dragenter"
    editor.page.wait_for_function(
        "t => t.ariaExpanded === 'true'", arg=toggle.element_handle()
    )
    assert editor.hover(editor.container("collapsed", "m2", "columns"), 0)
    editor.drop()
    first, second = raw(editor.save().collapsed)
    assert first[2]["columns"] == []
    assert second[2]["columns"][0]["id"] == "t1"


@pytest.mark.parametrize("height", [0.3, 0.5, 0.7])
def test_collapsed_block_opens_wherever_the_pointer_rests_on_it(open_editor, height):
    editor = open_editor(ArticlePage, body=[paragraph("p1"), multicolumns("m1")])
    for block_id in ("p1", "m1"):
        editor.block(block_id).locator("[data-panel-toggle]").first.click()
    editor.grab("p1")
    box = editor.block("m1").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] * height
    for step in range(12):
        editor.page.mouse.move(x + step % 2 * 4, y)
        editor.page.wait_for_timeout(60)
    toggle = editor.block("m1").locator("[data-panel-toggle]").first
    assert toggle.get_attribute("aria-expanded") == "true"
    editor.drop()


def test_drag_past_a_collapsed_block(open_editor):
    editor = open_editor(ArticlePage, body=[paragraph("p1"), multicolumns("m1")])
    for block_id in ("p1", "m1"):
        editor.block(block_id).locator("[data-panel-toggle]").first.click()
    editor.drag("p1", editor.container("body"), 1)
    assert [i for _, i, _ in raw(editor.save().body)] == ["m1", "p1"]


def test_text_is_not_lost_when_saving_right_after_a_move(open_editor):
    editor = open_editor(
        ArticlePage, body=[paragraph("p1", "Kept"), multicolumns("m1")]
    )
    # Editors only fill their form field 250 ms after a change: read it before that.
    editor.page.evaluate(
        """() => document.addEventListener("dragend", () => setTimeout(() => {
            const field = document.querySelector(
                '[data-contentpath="p1"] input[name$="-value"]');
            window.fieldAfterDrop = field.value;
        }))"""
    )
    editor.drag("p1", editor.container("body", "m1", "columns"), 0)
    editor.page.wait_for_function("() => window.fieldAfterDrop !== undefined")
    assert "Kept" in editor.page.evaluate("window.fieldAfterDrop")


def test_comments_follow_the_block(open_editor):
    card = {"type": "card", "id": "v1", "value": {"title": "Card", "text": ""}}
    editor = open_editor(
        ArticlePage, body=[multicolumns("m1", card), multicolumns("m2")]
    )
    page = editor.instance
    Comment.objects.create(
        page=page,
        user=get_user_model().objects.get(),
        text="Check this",
        contentpath="body.m1.columns.v1.title",
    )
    page.save_revision()
    editor.page.reload()
    editor.page.wait_for_selector("[data-streamfield-child]")
    editor.drag("v1", editor.container("body", "m2", "columns"), 0)
    editor.save()
    comment = Comment.objects.get()
    assert comment.contentpath == "body.m2.columns.v1.title"


def test_comment_of_another_user_stays_in_its_field(open_editor):
    """The server refuses to save it in another field: the page could not be saved."""
    editor = open_editor(
        ArticlePage, body=[multicolumns("m1")], collapsed=[multicolumns("m2")]
    )
    other = get_user_model().objects.create_user("other", "other@example.com", "x")
    Comment.objects.create(
        page=editor.instance, user=other, text="Hi", contentpath="body.m1.title"
    )
    editor.instance.save_revision()
    editor.page.reload()
    editor.page.wait_for_selector("[data-streamfield-child]")
    editor.grab("m1")
    assert editor.is_drop_zone(editor.container("body"))
    assert not editor.is_drop_zone(editor.container("collapsed"))
    editor.drop()
    editor.grab("m2")
    assert editor.is_drop_zone(editor.container("body"))
    editor.drop()


def test_comment_stays_anchored_after_moving_back(open_editor):
    card = {"type": "card", "id": "v1", "value": {"title": "Card", "text": ""}}
    editor = open_editor(
        ArticlePage, body=[multicolumns("m1", card), multicolumns("m2")]
    )
    Comment.objects.create(
        page=editor.instance,
        user=get_user_model().objects.get(),
        text="Hi",
        contentpath="body.m1.columns.v1.title",
    )
    editor.instance.save_revision()
    editor.page.reload()
    editor.page.wait_for_selector("[data-streamfield-child]")
    icon = editor.block("v1").locator(
        "[data-annotation], .w-field__comment-button--focus"
    )
    count = icon.count()
    assert count
    editor.drag("v1", editor.container("body", "m2", "columns"), 0)
    assert icon.count() == count
    editor.drag("v1", editor.container("body", "m1", "columns"), 0)
    assert icon.count() == count
    # Autosave loads all the comments again, and the fields find theirs.
    editor.page.evaluate(
        """() => {
            const { commentApp } = window.comments;
            const { comments } = commentApp.store.getState().comments;
            commentApp.updateData({
                comments: [...comments.values()].map((comment) => ({
                    pk: comment.remoteId, user: comment.author.id, text: comment.text,
                    contentpath: comment.contentpath, position: "", replies: [],
                    created_at: "2026-01-01T00:00:00Z", deleted: false, resolved: false,
                })),
                user: comments.values().next().value.author.id,
                authors: {},
            });
        }"""
    )
    assert icon.count() >= 1
    assert editor.page.evaluate(
        """() => [...window.comments.commentApp.store.getState().comments.comments.values()]
            .every(({ annotation }) => annotation.getAnchorNode().isConnected
                && annotation.node.isConnected)"""
    )


def test_choice_missing_from_the_target_is_not_erased(open_editor):
    def color(block_id, value):
        return {"type": "color", "id": block_id, "value": value}

    editor = open_editor(
        ArticlePage, body=[color("r", "red"), color("b", "blue"), multicolumns("m1")]
    )
    columns = editor.container("body", "m1", "columns")
    editor.grab("b")
    assert not editor.is_drop_zone(columns)
    editor.drop()
    editor.drag("r", columns, 0)
    blue, (_, _, value) = raw(editor.save().body)
    assert blue == ("color", "b", "blue")
    assert [(b["id"], b["value"]) for b in value["columns"]] == [("r", "red")]


def test_dropping_where_the_block_is_refused_changes_nothing(open_editor):
    card = {"type": "card", "id": "v1", "value": {"title": "Card", "text": ""}}
    editor = open_editor(
        ArticlePage,
        body=[multicolumns("m1", card), multicolumns("m2"), paragraph("p1")],
    )
    editor.grab("v1")
    assert editor.hover(editor.container("body", "m2", "columns"), 0)
    box = editor.block("p1").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    editor.page.mouse.move(x, y, steps=5)
    editor.page.mouse.move(x + 3, y)
    editor.page.wait_for_selector(".c-sf-drop-cancelled")
    editor.drop()
    assert editor.page.locator(".c-sf-drop-cancelled").count() == 0
    first, second, _ = raw(editor.save().body)
    assert [b["id"] for b in first[2]["columns"]] == ["v1"]
    assert second[2]["columns"] == []


def test_block_is_kept_when_it_cannot_be_created(open_editor):
    editor = open_editor(
        ArticlePage, body=[paragraph("p1", "Kept"), paragraph("p2"), multicolumns("m1")]
    )
    editor.page.evaluate(
        """() => {
            window.draftail.DraftailRichTextArea.prototype.render = () => {
                throw new Error("broken widget");
            };
        }"""
    )
    with editor.page.expect_event("pageerror"):
        editor.drag("p1", editor.container("body", "m1", "columns"), 0)
    assert len(editor.problems) == 1
    editor.problems.clear()
    # Dragging still works.
    editor.drag("p1", editor.container("body"), 1)
    _, (_, block_id, text), (_, _, value) = raw(editor.save().body)
    assert block_id == "p1"
    assert "Kept" in text
    assert value["columns"] == []


def test_comment_has_one_icon_when_the_block_cannot_be_created(open_editor):
    card = {"type": "card", "id": "v1", "value": {"title": "Card", "text": ""}}
    editor = open_editor(
        ArticlePage, body=[multicolumns("m1", card), multicolumns("m2")]
    )
    Comment.objects.create(
        page=editor.instance,
        user=get_user_model().objects.get(),
        text="Hi",
        contentpath="body.m1.columns.v1.title",
    )
    editor.instance.save_revision()
    editor.page.reload()
    editor.page.wait_for_selector("[data-streamfield-child]")
    icon = editor.block("v1").locator(
        "[data-annotation], .w-field__comment-button--focus"
    )
    count = icon.count()
    columns = editor.container("body", "m2", "columns")
    before = columns.evaluate("element => element.children.length")
    editor.page.evaluate(
        """() => {
            window.draftail.DraftailRichTextArea.prototype.render = () => {
                throw new Error("broken widget");
            };
        }"""
    )
    with editor.page.expect_event("pageerror"):
        editor.drag("v1", columns, 0)
    assert len(editor.problems) == 1
    editor.problems.clear()
    assert icon.count() == count
    assert columns.evaluate("element => element.children.length") == before


def test_editors_of_the_original_are_unmounted(open_editor):
    editor = open_editor(ArticlePage, body=[paragraph("p1"), multicolumns("m1")])
    wrapper = editor.block("p1").locator("[data-draftail-editor-wrapper]")
    original = wrapper.element_handle()
    is_mounted = "element => !!element._reactRootContainer"
    assert original.evaluate(is_mounted)
    editor.drag("p1", editor.container("body", "m1", "columns"), 0)
    assert not original.evaluate(is_mounted)
    assert wrapper.evaluate(is_mounted)


def test_not_cancelled_inside_a_place_that_accepts_the_block(open_editor):
    """Between two accepting lists, e.g. over the label of the columns."""
    text = {"type": "text", "id": "t1", "value": "<p>Text</p>"}
    editor = open_editor(ArticlePage, body=[paragraph("p1"), multicolumns("m1", text)])
    columns = editor.container("body", "m1", "columns")
    editor.grab("p1")
    assert editor.hover(columns, 1)
    box = columns.bounding_box()
    editor.page.mouse.move(box["x"] + 200, box["y"] - 8)
    editor.page.mouse.move(box["x"] + 201, box["y"] - 8)
    assert editor.ghost_position(columns) is not None
    assert editor.page.locator(".c-sf-drop-cancelled").count() == 0
    editor.page.mouse.move(5, 5)
    editor.page.mouse.move(6, 5)
    assert editor.page.locator(".c-sf-drop-cancelled").count() == 1
    editor.drop()


def test_not_cancelled_over_a_list_inside_the_dragged_block(open_editor):
    editor = open_editor(
        ArticlePage, body=[multicolumns("m1")], collapsed=[multicolumns("m2")]
    )
    target = editor.container("collapsed")
    editor.grab("m1")
    assert editor.hover(target, 0)
    box = editor.container("m1", "columns").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    editor.page.mouse.move(x, y)
    editor.page.mouse.move(x + 1, y)
    assert editor.ghost_position(target) == 0
    assert editor.page.locator(".c-sf-drop-cancelled").count() == 0
    editor.drop()
    page = editor.save()
    assert raw(page.body) == []
    assert [i for _, i, _ in raw(page.collapsed)] == ["m1", "m2"]


def test_escape_leaves_the_block_in_its_parent(open_editor):
    editor = open_editor(ArticlePage, body=[paragraph("p1"), multicolumns("m1")])
    editor.grab("p1")
    assert editor.hover(editor.container("body", "m1", "columns"), 0)
    editor.page.keyboard.press("Escape")
    editor.page.wait_for_selector(".sortable-ghost", state="detached")
    editor.page.mouse.up()
    assert [i for _, i, _ in raw(editor.save().body)] == ["p1", "m1"]


def test_inline_comments_follow_the_block(open_editor):
    text = {"type": "text", "id": "t1", "value": "<p>Hello world</p>"}
    editor = open_editor(
        ArticlePage, body=[multicolumns("m1", text), multicolumns("m2")]
    )
    comment = Comment.objects.create(
        page=editor.instance,
        user=get_user_model().objects.get(),
        text="Check this",
        contentpath="body.m1.columns.t1",
        position='[{"key": "abcde", "start": 0, "end": 5}]',
    )
    # The position refers to a paragraph by its key, which the saved text holds.
    editor.instance.body = json.dumps(
        [
            multicolumns(
                "m1", {**text, "value": '<p data-block-key="abcde">Hello world</p>'}
            ),
            multicolumns("m2"),
        ]
    )
    editor.instance.save_revision()
    editor.page.reload()
    editor.page.wait_for_selector("[data-streamfield-child]")
    editor.drag("t1", editor.container("body", "m2", "columns"), 0)
    _, (_, _, value) = raw(editor.save().body)
    assert "Hello world" in value["columns"][0]["value"]
    comment.refresh_from_db()
    assert comment.contentpath == "body.m2.columns.t1"
    assert json.loads(comment.position)[0]["end"] == 5


def test_collapsed_block_keeps_its_summary(open_editor):
    editor = open_editor(ArticlePage, body=[paragraph("p1"), multicolumns("m1")])
    editor.block("p1").locator("[data-panel-toggle]").click()
    editor.drag("p1", editor.container("body", "m1", "columns"), 0)
    heading = editor.block("p1").locator("[data-panel-heading-text]")
    assert heading.inner_text() == "Hello"
    toggle = editor.block("p1").locator("[data-panel-toggle]")
    assert toggle.get_attribute("aria-expanded") == "false"


def test_touch(open_editor):
    editor = open_editor(ArticlePage, body=[paragraph("p1"), multicolumns("m1")])
    cdp = editor.page.context.new_cdp_session(editor.page)

    def touch(kind, *points):
        cdp.send(
            "Input.dispatchTouchEvent",
            {"type": kind, "touchPoints": [{"x": x, "y": y} for x, y in points]},
        )
        editor.page.wait_for_timeout(50)

    def center(locator):
        box = locator.bounding_box()
        return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2

    handle = editor.block("p1").locator("[data-streamfield-action=DRAG]")
    gap = editor.container("body", "m1", "columns").locator("> *").first
    x, y = center(handle)
    touch("touchStart", (x, y))
    for step in range(1, 4):
        touch("touchMove", (x, y + 10 * step))
    target = center(gap)
    touch("touchMove", target)
    touch("touchMove", target)
    touch("touchEnd")
    ((_, _, value),) = raw(editor.save().body)
    assert [b["id"] for b in value["columns"]] == ["p1"]
