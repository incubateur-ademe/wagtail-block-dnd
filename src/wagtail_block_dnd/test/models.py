"""Blocks named like those of Sites Conformes, where the rich text of the page body is a
"paragraph" and the one of a column a "text"."""

from wagtail import blocks
from wagtail.admin.panels import FieldPanel
from wagtail.contrib.typed_table_block.blocks import TypedTableBlock
from wagtail.fields import StreamField
from wagtail.models import Page


class ButtonBlock(blocks.StructBlock):
    label = blocks.CharBlock()
    url = blocks.URLBlock(required=False)


class CardBlock(blocks.StructBlock):
    title = blocks.CharBlock()
    text = blocks.RichTextBlock(required=False)


class VerticalCardBlock(CardBlock):
    pass


class ColumnBlock(blocks.StreamBlock):
    text = blocks.RichTextBlock(label="Rich text")
    plain = blocks.RichTextBlock()
    table = TypedTableBlock([("text", blocks.CharBlock())])
    card = VerticalCardBlock()
    color = blocks.ChoiceBlock(choices=[("red", "Red")], required=False)


class MultiColumnsBlock(blocks.StructBlock):
    title = blocks.CharBlock(required=False)
    columns = ColumnBlock()


class ButtonsBlock(blocks.StructBlock):
    buttons = blocks.ListBlock(ButtonBlock(), max_num=2)


class ArticlePage(Page):
    hero = StreamField([("button", ButtonBlock())], blank=True, max_num=1)
    body = StreamField(
        [
            ("paragraph", blocks.RichTextBlock(label="Rich text")),
            ("plain", blocks.RichTextBlock(features=["bold"])),
            ("card", CardBlock()),
            (
                "color",
                blocks.ChoiceBlock(
                    choices=[("red", "Red"), ("blue", "Blue")], required=False
                ),
            ),
            (
                "table",
                TypedTableBlock(
                    [("text", blocks.CharBlock()), ("number", blocks.IntegerBlock())]
                ),
            ),
            ("multicolumns", MultiColumnsBlock()),
            ("buttons", ButtonsBlock()),
        ],
        blank=True,
    )
    # Collapsed, as in Sites Conformes.
    collapsed = StreamField(
        [("multicolumns", MultiColumnsBlock())], blank=True, collapsed=True
    )

    content_panels = [
        *Page.content_panels,
        FieldPanel("hero"),
        FieldPanel("body"),
        FieldPanel("collapsed"),
    ]
