# wagtail-block-dnd

Drag a StreamField block into any compatible parent block, or another StreamField, of the
Wagtail admin. Made for [Sites Conformes](https://github.com/numerique-gouv/sites-conformes),
works with any Wagtail site.

Wagtail only lets a block move among its siblings
([wagtail/wagtail#8339](https://github.com/wagtail/wagtail/issues/8339)). With this package,
the same handle moves a paragraph of the page body into a column, a card out of a grid, or a
button from the hero to a list of buttons in the body:

- the places that accept the block are outlined, as well as the collapsed blocks that have one
  inside;
- blocks make room as you drag, as they already do among siblings;
- resting on a collapsed block for half a second opens it;
- comments follow the block, and so does its id;
- pressing <kbd>Esc</kbd> leaves the block in its parent. So does dropping it over a place that
  does not accept it: it fades to show it. Among its siblings, it keeps its new position, as in
  Wagtail.

It is a backport of a change written for Wagtail itself, see [upstream/](upstream/README.md).

## Where a block can go

Wherever nothing would be lost:

- the target has a block with the **same name and the same Python class**, and so does
  everything inside the dragged block. The items of a list have no name: only their class
  matters;
- if no block has the same name, one with the **same class and the same label** will do.
  Sites Conformes' rich text is a `paragraph` in the page body and a `text` in a column, and
  editors see "Texte riche" in both;
- a rich text block only goes where its editor has at least the same formats, and a choice
  block where its selected choices exist;
- an item of a list only goes into a stream that has a single block of its class;
- its comments must be able to follow: Wagtail has none inside an inline panel, and does not let
  users move each other's comments to another field.

Above `max_num` or `block_counts`, Wagtail shows its usual error, as when adding a block.

A vertical card (item grid, columns) and a horizontal card (page body) are two different
blocks in Sites Conformes: one cannot be dropped in place of the other.

## Install

The package is not on PyPI yet: install it from a checkout.

```sh
uv add ../wagtail-block-dnd
```

```python
INSTALLED_APPS = [
    "wagtail_block_dnd",
    # …
]
```

No migration, no setting. Requires Wagtail 7.4 or later.

## Limits

- Moves are within one edit form. To copy a block to another page, see
  [wagtail-block-clipboard](https://github.com/incubateur-ademe/wagtail-block-clipboard);
  both packages can be installed together.
- The page types of a chooser, or limits such as `max_length`, are not compared: the validation
  on save reports a value the target does not accept.
- Wagtail's autosave can miss a move, with or without this package, when another autosave is
  running at that moment. Save before leaving the page.
- There is no keyboard equivalent for moving a block to another parent yet. Wagtail's "Move
  up" and "Move down" buttons still work among siblings.
- With touch, the page does not scroll by itself while dragging, as in Wagtail.
- When a tall open block moves, the blocks around it shift: check the highlighted place before
  dropping it, or collapse it first.
- Validation errors shown on a block disappear when it moves, until the next save.

## How it hooks into Wagtail

Wagtail has no extension point for this. `block-dnd.js` adds to the class behind `StreamBlock`
and `ListBlock` the methods of the upstream change, under the same names, and `apps.py` adds
each block's Python class to what the admin receives (`meta.blockClass`). Both rely on Wagtail
internals: the tests drive a real browser, run them before a Wagtail upgrade.

On a Wagtail that has the upstream change, the package detects it and only keeps the rule on
labels.

## Development

```sh
just install
just test
just test-sites-conformes  # the same moves in the published Sites Conformes
just demo                  # http://localhost:8000/admin/, admin / admin
```
