from functools import wraps

from django import forms
from django.apps import AppConfig
from django.utils.functional import cached_property


def expose_block_class(adapter_class):
    """Send the Python class of each block to the admin, as `meta.blockClass`.

    The admin only knows a block's type name and kind, not whether two blocks are the same."""
    js_args = adapter_class.js_args

    @wraps(js_args)
    def js_args_with_block_class(self, block):
        args = js_args(self, block)
        # The meta dict is the last argument of every block adapter.
        # wagtail-block-clipboard sets the same key to the same value.
        if isinstance(args[-1], dict):
            args[-1]["blockClass"] = (
                f"{type(block).__module__}.{type(block).__qualname__}"
            )
        return args

    adapter_class.js_args = js_args_with_block_class


def add_media(adapter_class):
    """Load the script right after Wagtail's StreamField one, wherever it is loaded."""
    wagtail_media = adapter_class.media.func

    def media(self):
        return wagtail_media(self) + forms.Media(
            # Wagtail's script is named again to keep ours after it once media are merged.
            js=[*wagtail_media(self)._js, "wagtail_block_dnd/block-dnd.js"],
            css={"all": ["wagtail_block_dnd/block-dnd.css"]},
        )

    adapter_class.media = cached_property(media)
    adapter_class.media.__set_name__(adapter_class, "media")


class WagtailBlockDndConfig(AppConfig):
    name = "wagtail_block_dnd"
    verbose_name = "Wagtail block drag and drop"

    def ready(self):
        from wagtail.blocks import Block
        from wagtail.blocks.field_block import FieldBlockAdapter
        from wagtail.blocks.list_block import ListBlockAdapter
        from wagtail.blocks.static_block import StaticBlockAdapter
        from wagtail.blocks.stream_block import StreamBlockAdapter
        from wagtail.blocks.struct_block import StructBlockAdapter
        from wagtail.contrib.typed_table_block.blocks import TypedTableBlockAdapter

        # Wagtail sends the class itself once it has the upstream change.
        if not hasattr(Block, "class_path"):
            for adapter_class in (
                FieldBlockAdapter,
                ListBlockAdapter,
                StaticBlockAdapter,
                StreamBlockAdapter,
                StructBlockAdapter,
                TypedTableBlockAdapter,
            ):
                expose_block_class(adapter_class)
        for adapter_class in (ListBlockAdapter, StreamBlockAdapter):
            add_media(adapter_class)
