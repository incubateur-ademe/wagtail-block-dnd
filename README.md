# wagtail-block-dnd

Drag a StreamField block into another compatible parent block or StreamField: a paragraph into
a column, a card out of a grid. Wagtail only moves blocks among their siblings
([wagtail#8339](https://github.com/wagtail/wagtail/issues/8339)). Made for
[Sites Conformes](https://github.com/numerique-gouv/sites-conformes), works with any Wagtail
7.4+ site.

While dragging, the places that accept the block are outlined, and collapsed blocks open when
you rest on them. Comments and the block's id follow it. <kbd>Esc</kbd>, or dropping where the
block is refused, leaves it in its parent.

## Install

```sh
uv add git+https://github.com/incubateur-ademe/wagtail-block-dnd
```

Add `"wagtail_block_dnd"` to `INSTALLED_APPS`. No migration, no setting.

## Where a block can go

Only where nothing would be lost: the target must have a block of the **same Python class**
with the **same name**, or, failing that, the only one with the **same label** (Sites
Conformes' "Texte riche" is a `paragraph` in the body and a `text` in a column). The same
applies to everything inside the block. A rich text block also needs the same formats, and a
choice block its selected choice. Above `max_num`, Wagtail shows its usual error.

## Limits

- Within one page. To copy between pages, see
  [wagtail-block-clipboard](https://github.com/incubateur-ademe/wagtail-block-clipboard).
- No keyboard alternative yet.
- Save before leaving: Wagtail's autosave can miss a move, with or without this package.

## How it works

It backports a change proposed to Wagtail, see [upstream/](upstream/README.md), and patches
Wagtail internals: run the browser tests before upgrading Wagtail. Once Wagtail has the change,
the package only adds the label rule.

## Development

```sh
just install
just test
just test-sites-conformes
just demo  # http://localhost:8000/admin/, admin / admin
```
