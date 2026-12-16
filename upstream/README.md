# The change for Wagtail

The patches in this folder are the same feature for Wagtail's `main`, with its unit tests,
documentation and release notes. The package backports them. They apply on
[fa580dd](https://github.com/wagtail/wagtail/commit/fa580dd) (8.2 in development):

```sh
git am ../wagtail-block-dnd/upstream/*.patch
```

1. **Fix dragging after a deletion.** A bug of Wagtail on its own: delete a block, then drag
   another, and the wrong one moves.
2. **Fill in the rich text input straight away.** Another one: duplicate a rich text block and
   save within 250 ms, and the copy is empty.
3. **Drag between StreamBlocks and ListBlocks.** The feature asked for in
   [#8339](https://github.com/wagtail/wagtail/issues/8339) and
   [#9757](https://github.com/wagtail/wagtail/issues/9757), left out of
   [#12790](https://github.com/wagtail/wagtail/pull/12790), which added drag and drop.

The first two can be proposed on their own.

## Choices that follow Wagtail

| Choice | Why |
|---|---|
| Sortable's own `group` option, no new interface | #12790 already uses Sortable |
| Same type name **and** same class | The rule wanted in #8339: a `heading` must not become a `quote` because both are a `CharBlock` |
| A place that does not accept the block ignores it, and dropping it there cancels | What #8339 expects from drag and drop |
| Other users' comments stay in their field | The server already refuses to save them elsewhere |
| Siblings swap as before | Only a block with a place inside waits for the pointer to be almost past it |
| Too many blocks shows an error instead of refusing | What the "+" button does |
| The block is created again from its state, its id kept | Field names depend on the position, and "Duplicate" works this way |

Only the package accepts another name when the label is the same.

## Open questions for the maintainers

- There is no way to do it without dragging, which
  [WCAG 2.5.7](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html) asks for.
  A "Move to…" action could come with the feature or after it.
- `meta.blockClass` sends the dotted path of block classes to the editor.
- Field names, ids and React editors are tied to a position, so the block is created again. If
  that fails, `_undoInsert` puts the sequence back as it was.

## Before opening a pull request

Wagtail's
[guidelines](https://docs.wagtail.org/en/latest/contributing/general_guidelines.html#use-of-generative-ai)
ask contributors to understand the change, to write the description themselves and to fill in
its "AI usage" part.

## Checking both versions

The browser tests of the package also run against a checkout with the patches, after
`npm ci && npm run build` in it:

```sh
uv run --with-editable ../wagtail pytest
```
