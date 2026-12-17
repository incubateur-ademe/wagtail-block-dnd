# wagtail-block-dnd

Wagtail lets you drag a StreamField block up and down among its siblings, but not into another
block ([wagtail#8339](https://github.com/wagtail/wagtail/issues/8339)). This package allows it,
for example to move a paragraph from the page body into a column.

We built it for [Sites Conformes](https://github.com/numerique-gouv/sites-conformes), the French
government's Wagtail-based site builder, but it works on any Wagtail 7.4+ site.

While you drag, places that will accept the block get a dashed outline. Hovering over a
collapsed block for half a second expands it so you can drop inside. If you press Esc, or let go
somewhere the block isn't allowed, it goes back to where it was. The block keeps its id and any
Wagtail comments attached to it.

## Installation

```sh
uv add wagtail-block-dnd
```

and add `"wagtail_block_dnd"` to `INSTALLED_APPS`. There are no migrations or settings.

## Which blocks go where

A block is only accepted where none of its content would be lost. It can be dropped into a
StreamBlock or ListBlock that has a child block of the same Python class with the same block
name. If there's no such child, we compare labels: if exactly one child block has the same class
and label, that one is used. (In Sites Conformes, rich text is called `paragraph` in the page
body and `text` in columns, but both are labelled "Texte riche", so this is what makes moving
text into a column work.)

Nested blocks are checked the same way. Rich text can't go to an editor with fewer features
(bold, links, headings…) than the one it comes from, and a choice block can't go somewhere its
current value isn't one of the choices. If the target is already full (`max_num`), the block is
added anyway and Wagtail shows the same error as when you add one too many.

## Limitations

- You can't move blocks between pages, only inside the page you're editing.
- There's no keyboard alternative yet.
- Wagtail's autosave occasionally doesn't pick up a reordering. That's a Wagtail bug and happens
  without this package as well, so save manually before you leave the page.

## How it works

Wagtail doesn't provide a hook for this, so the package patches parts of the StreamField admin
JavaScript. We've written the same change as a patch against Wagtail itself, see
[upstream/](https://github.com/incubateur-ademe/wagtail-block-dnd/tree/main/upstream). If a
later Wagtail release includes it, the package detects it, drops its own copy of the change and
only adds the label comparison.

Since we depend on Wagtail internals, clone this repository and run `just test` (browser tests
with Playwright) against a new Wagtail version before upgrading.

## Development

You'll need [uv](https://docs.astral.sh/uv/) and [just](https://just.systems/).

```sh
just install               # dependencies and the Playwright browser
just test
just test-sites-conformes  # same tests against the published Sites Conformes
just demo                  # http://localhost:8000/admin/ (admin / admin)
```
