/*
 * Drag a StreamField block into any StreamBlock or ListBlock of the form that can hold it.
 *
 * This is a backport of a change proposed to Wagtail (see upstream/ in the repository): the
 * methods have the names and the bodies they have there. Once Wagtail has them, only
 * `matchLabels` below is still needed.
 */
(() => {
  const { FieldBlock, StreamBlock } = window.wagtailStreamField.blocks;
  // BaseSequenceBlock, which Wagtail does not expose: the parent of StreamBlock and ListBlock.
  const proto = Object.getPrototypeOf(StreamBlock.prototype);
  if (proto.wagtailBlockDnd) return;
  proto.wagtailBlockDnd = true;

  if (!proto.receiveBlock) backport();
  matchLabels();

  /**
   * Type names change with the level in Sites Conformes: the rich text of the page body is a
   * "paragraph", the one of a column a "text". Editors see the same label, so when no block
   * has the right name, accept the only one with the same class and the same label.
   */
  function matchLabels() {
    const { isSameType } = proto;
    proto.isSameType = function isSameTypeOrLabel(child, blockDef) {
      if (isSameType.call(this, child, blockDef)) return true;
      const blockDefs = this.getBlockGroups().flatMap(([, defs]) => defs);
      if (blockDefs.some(({ name }) => name === child.type)) return false;
      const { blockClass, label } = child.blockDef.meta;
      const matches = blockDefs.filter(
        ({ meta }) => meta.blockClass === blockClass && meta.label === label,
      );
      return matches.length === 1 && matches[0] === blockDef;
    };
  }

  function backport() {
    /* ── compatibility.js ─────────────────────────────────────────────────────── */

    const hasAllFormats = (sourceOptions = {}, targetOptions = {}) =>
      ['blockTypes', 'inlineStyles', 'entityTypes'].every((kind) => {
        const available = (targetOptions[kind] || []).map(({ type }) => type);
        return (sourceOptions[kind] || []).every(({ type }) => available.includes(type));
      });

    /** The values that a widget made of options, radio buttons or checkboxes can take. */
    const getChoices = ({ html = '' } = {}) => {
      const template = document.createElement('template');
      template.innerHTML = html;
      return Array.from(
        template.content.querySelectorAll(
          'option, [type="radio"], [type="checkbox"]',
        ),
        ({ value }) => value,
      );
    };

    /** Whether the selected choices of a widget are available in another one. */
    const hasSelectedChoices = (source, target, state) => {
      if (!source?.html || source.html === target?.html) return true;
      const selected = [].concat(state ?? []);
      const available = getChoices(target);
      return getChoices(source)
        .filter((value) => selected.includes(value))
        .every((value) => available.includes(value));
    };

    /**
     * Whether a block can be re-created from its state under another definition without
     * losing anything: both must come from the same Python class, and so must all the
     * blocks they contain.
     */
    const isCompatible = (source, target, state) => {
      if (source === target) return true;
      if (
        !source.meta.blockClass ||
        source.meta.blockClass !== target.meta.blockClass
      ) {
        return false;
      }

      // ListBlock
      if (source.childBlockDef) {
        return state.every(({ value }) =>
          isCompatible(source.childBlockDef, target.childBlockDef, value),
        );
      }

      // StreamBlock: only the types in use matter.
      if (source.groupedChildBlockDefs) {
        return state.every(({ type, value }) => {
          const targetChild = target.childBlockDefsByName[type];
          return (
            !!targetChild &&
            isCompatible(source.childBlockDefsByName[type], targetChild, value)
          );
        });
      }

      // StructBlock
      if (source.childBlockDefsByName) {
        const children = Object.entries(source.childBlockDefsByName);
        return (
          children.length === Object.keys(target.childBlockDefsByName).length &&
          children.every(([name, child]) => {
            const targetChild = target.childBlockDefsByName[name];
            return !!targetChild && isCompatible(child, targetChild, state[name]);
          })
        );
      }

      // TypedTableBlock
      if (source.childBlockDefs) {
        const find = (def, type) => def.childBlockDefs.find((c) => c.name === type);
        return (state?.columns || []).every(({ type }, i) => {
          const targetChild = find(target, type);
          return (
            !!targetChild &&
            state.rows.every(({ values }) =>
              isCompatible(find(source, type), targetChild, values[i]),
            )
          );
        });
      }

      // FieldBlock and StaticBlock
      return (
        hasAllFormats(source.widget?.options, target.widget?.options) &&
        hasSelectedChoices(source.widget, target.widget, state)
      );
    };

    /* ── CommentApp ───────────────────────────────────────────────────────────── */

    const selectCommentsUnderContentPath = (state, contentPath) =>
      [...state.comments.comments.values()].filter(
        ({ contentpath, deleted, resolved }) =>
          !deleted &&
          !resolved &&
          (contentpath === contentPath || contentpath.startsWith(`${contentPath}.`)),
      );

    /** Move the active comments of a content path, and of everything under it, to another one. */
    const moveContentPath = (commentApp, oldContentPath, newContentPath) => {
      selectCommentsUnderContentPath(
        commentApp.store.getState(),
        oldContentPath,
      ).forEach(({ annotation, contentpath, localId }) => {
        // Remove the icon of the field that the comment leaves.
        annotation?.onDelete?.();
        commentApp.store.dispatch({
          type: 'update-comment',
          commentId: localId,
          update: {
            contentpath: newContentPath + contentpath.slice(oldContentPath.length),
            // The field at the new content path will provide its own annotation.
            annotation: null,
          },
        });
      });
    };

    /**
     * Whether the user may move the comments of a content path, and of everything under it.
     * As checked on the server, other users' comments have to stay in the same model field.
     */
    const canMoveContentPath = (commentApp, oldContentPath, newContentPath) => {
      const state = commentApp.store.getState();
      const isSameField =
        oldContentPath.split('.')[0] === newContentPath.split('.')[0];
      return selectCommentsUnderContentPath(state, oldContentPath).every(
        ({ author }) =>
          !!newContentPath &&
          (isSameField || (!!author && author.id === state.settings.user?.id)),
      );
    };

    /** Once a field is removed from the page, leave its comments to the one that replaces it. */
    const ignoreRemovedFields = () => {
      if (!window.comments) return;
      const { commentApp, initAddCommentButton } = window.comments;
      window.comments.initAddCommentButton = (button) => {
        const { store } = commentApp;
        const { subscribe } = store;
        store.subscribe = (listener) =>
          subscribe(() => {
            if (button.isConnected) listener();
          });
        try {
          initAddCommentButton(button);
        } finally {
          store.subscribe = subscribe;
        }
      };
    };
    if (window.comments || document.readyState !== 'loading') ignoreRemovedFields();
    else document.addEventListener('DOMContentLoaded', ignoreRemovedFields);

    /* ── DraftailRichTextArea ─────────────────────────────────────────────────── */

    /**
     * Editors only update their input after a delay: fill it in straight away, so the content
     * isn't lost if the form is saved in the meantime.
     */
    const fillRichTextInputs = () => {
      const { DraftailRichTextArea } = window.draftail || {};
      if (!DraftailRichTextArea || DraftailRichTextArea.wagtailBlockDnd) return;
      DraftailRichTextArea.wagtailBlockDnd = true;
      const { render } = DraftailRichTextArea.prototype;
      DraftailRichTextArea.prototype.render = function renderFilled(...args) {
        const initialState = args[3];
        const bound = render.apply(this, args);
        if (initialState.getCurrentContent && bound.input.value === 'null') {
          const raw = window.DraftJS.convertToRaw(initialState.getCurrentContent());
          const formats = (this.options.inlineStyles || []).map(({ type }) => type);
          raw.blocks.forEach((block) => {
            // Comments are displayed as inline styles.
            block.inlineStyleRanges = block.inlineStyleRanges.filter(({ style }) =>
              formats.includes(style),
            );
          });
          bound.input.value = JSON.stringify(raw);
        }
        return bound;
      };
    };

    /* ── BaseSequenceBlock ────────────────────────────────────────────────────── */

    /** How long to hover over a collapsed block while dragging before it expands. */
    const EXPAND_DELAY = 500;

    /** The child being dragged, and its definition in each sequence it was tried in. */
    let dragged = null;

    /** The sequence of each container element. */
    const sequences = new WeakMap();

    const CONTAINERS =
      '[data-streamfield-stream-container], [data-streamfield-list-container]';

    /** Show all the sequences that accept the dragged block. */
    const toggleDropZones = (isDragging) => {
      document.querySelectorAll(CONTAINERS).forEach((container) => {
        container.classList.toggle(
          'c-sf-drop-zone',
          isDragging && !!sequences.get(container)?._canReceiveDragged(),
        );
      });
    };

    /** Get the toggle of a collapsed block that has a place for the dragged block inside. */
    const getExpandableToggle = (element) => {
      const toggle = element?.querySelector('[data-panel-toggle]');
      return toggle?.getAttribute('aria-expanded') === 'false' &&
        element.querySelector('.c-sf-drop-zone')
        ? toggle
        : null;
    };

    /** Whether all the fields of a block have a widget: they have none if it failed to render. */
    const isRendered = (block) => {
      if (block instanceof FieldBlock) return !!block.widget;
      const blocks =
        block.children?.map((child) => child.block) ||
        block.rows?.flatMap((row) => row.blocks) ||
        Object.values(block.childBlocks || {});
      return blocks.every(isRendered);
    };

    /** Show whether dropping the block now would leave it where it was. */
    const setCancelled = (isCancelled) => {
      dragged.isCancelled = isCancelled;
      dragged.child.element.classList.toggle('c-sf-drop-cancelled', isCancelled);
    };

    /**
     * While dragging, keep track of whether the pointer is in a sequence that refuses the block,
     * and expand a collapsed block when it rests on it, if the dragged block has a place inside.
     */
    const trackPointer = ({ clientX, clientY }) => {
      // The page can shift under a still pointer: only moving it can cancel what is shown.
      if (dragged.clientX === clientX && dragged.clientY === clientY) return;
      Object.assign(dragged, { clientX, clientY });
      const { child } = dragged;
      const over = document.elementFromPoint(clientX, clientY);
      // The sequences inside the dragged block are not places for it.
      let sequenceElement = child.element.contains(over) ? child.element : over;
      while (sequenceElement && !sequences.has(sequenceElement)) {
        sequenceElement = sequenceElement.parentElement;
      }
      setCancelled(
        child.element.parentElement !==
          child.sequence.sequenceContainer.get(0) &&
          !sequenceElement?.classList.contains('c-sf-drop-zone'),
      );

      const panel = over?.closest('[data-panel]');
      if (panel === dragged.hovered?.panel) return;
      clearTimeout(dragged.hovered?.timeout);
      dragged.hovered = { panel };

      const toggle = getExpandableToggle(panel);
      if (toggle) {
        // `toggleCollapsiblePanel` is not exposed, but Wagtail expands a panel on this event.
        const content = document.getElementById(toggle.getAttribute('aria-controls'));
        dragged.hovered.timeout = setTimeout(
          () => content.dispatchEvent(new Event('beforematch')),
          EXPAND_DELAY,
        );
      }
    };

    const { initDragNDrop } = proto;

    Object.assign(proto, {
      initDragNDrop() {
        initDragNDrop.call(this);
        fillRichTextInputs();
        const container = this.sequenceContainer.get(0);
        sequences.set(container, this);
        const options = {
          group: {
            name: 'w-streamfield',
            // Accept blocks from other sequences, if they can be one of ours.
            put: () => this._canReceiveDragged(),
          },
          // Only drag blocks, not insertion controls or the hidden leftovers of deleted blocks.
          draggable: '[data-streamfield-child]:not([aria-hidden])',
          onStart: ({ item }) => {
            const child = this.children.find(({ element }) => element === item);
            dragged = { child, blockDefs: new Map() };
            toggleDropZones(true);
            // Capture these events, as Sortable stops their propagation.
            document.addEventListener('dragover', trackPointer, true);
            document.addEventListener('pointermove', trackPointer, true);
          },
          onMove: (
            { to, dragged: element, related, willInsertAfter },
            { clientX, clientY },
          ) => {
            // The page shifts when a tall block moves: that alone must not change its sequence.
            const { changedAt } = dragged;
            if (
              changedAt &&
              to !== element.parentElement &&
              Math.hypot(
                clientX - changedAt.clientX,
                clientY - changedAt.clientY,
              ) < 5
            ) {
              return false;
            }
            // Leave room to reach the places inside a block: only swap when almost past it.
            if (!related.querySelector('.c-sf-drop-zone')) return true;
            const { top, height } = related.getBoundingClientRect();
            const position = (clientY - top) / height;
            return willInsertAfter ? position > 0.75 : position < 0.25;
          },
          onChange: ({ originalEvent }) => {
            dragged.changedAt = originalEvent;
            setCancelled(false);
          },
          onEnd: ({ to, newDraggableIndex, originalEvent }) => {
            const { child, blockDefs, isCancelled, hovered } = dragged;
            // Not a "drop" if the user pressed Escape or left the window.
            const isDropped =
              !isCancelled &&
              !['dragend', 'pointercancel', 'touchcancel'].includes(
                originalEvent?.type,
              );
            setCancelled(false);
            clearTimeout(hovered?.timeout);
            document.removeEventListener('dragover', trackPointer, true);
            document.removeEventListener('pointermove', trackPointer, true);
            toggleDropZones(false);
            dragged = null;

            // Sortable moved the element: put it back, for our methods to move it with its inserter.
            $(child.element).insertAfter(this.inserters[child.index].element);
            if (to === container) {
              this.moveBlock(child.index, newDraggableIndex);
            } else if (isDropped) {
              const sequence = sequences.get(to);
              try {
                sequence.receiveBlock(
                  child,
                  newDraggableIndex,
                  blockDefs.get(sequence),
                );
              } catch (error) {
                // Report it once Sortable has finished, or it could not drag anything else.
                setTimeout(() => {
                  throw error;
                });
              }
            }
          },
        };
        Object.entries(options).forEach(([name, value]) => {
          this.sortable.option(name, value);
        });
      },

      _canReceiveDragged() {
        if (!dragged) return false;
        const { child, blockDefs } = dragged;
        if (child.sequence === this) return true;
        if (!blockDefs.has(this)) {
          let blockDef;
          try {
            dragged.state ??= child.block.getState();
            if (this._canReceiveComments(child)) {
              blockDef = this.getBlockDefForChild(child, dragged.state);
            }
          } catch {
            // A widget that cannot provide its state: the block can only move among its siblings.
          }
          blockDefs.set(this, blockDef);
        }
        return !!blockDefs.get(this);
      },

      _getChildContentPath(id) {
        const contentPath = window.comments?.getContentPath(
          this.sequenceContainer.get(0),
        );
        return contentPath ? `${contentPath}.${id}` : '';
      },

      /** Whether the comments of a child of another sequence can follow it into this one. */
      _canReceiveComments(child) {
        const commentApp = window.comments?.commentApp;
        return (
          !commentApp ||
          !child.getContentPath() ||
          canMoveContentPath(
              commentApp,
              child.getContentPath(),
              this._getChildContentPath(child.id),
            )
        );
      },

      /**
       * Whether a child of another sequence has the type name of a definition of this one.
       * Children of a ListBlock have no name: only their class matters.
       */
      isSameType(child, blockDef) {
        return !blockDef.name || !child.type || blockDef.name === child.type;
      },

      /** Find the definition that a child of another sequence would have in this one. */
      getBlockDefForChild(child, state = child.block.getState()) {
        const matches = this.getBlockGroups()
          .flatMap(([, blockDefs]) => blockDefs)
          .filter(
            (blockDef) =>
              this.isSameType(child, blockDef) &&
              isCompatible(child.blockDef, blockDef, state),
          );
        // A child of a ListBlock has no name to choose between several blocks of its class.
        return matches.length === 1 ? matches[0] : undefined;
      },

      /**
       * Move a child of another sequence into this one.
       *
       * The names of form fields depend on the sequence, so the block is created again from
       * its state, with the same id, and the original is marked as deleted.
       */
      receiveBlock(child, index, blockDef = this.getBlockDefForChild(child)) {
        const state = child.block.getState();
        const id = child.id || crypto.randomUUID();
        const collapsed =
          child.toggleElement.getAttribute('aria-expanded') === 'false';

        // Move the comments first, for the new fields to find them.
        const commentApp = window.comments?.commentApp;
        const oldContentPath = child.getContentPath();
        const newContentPath = this._getChildContentPath(id);
        const hasComments = commentApp && oldContentPath && newContentPath;
        if (hasComments) moveContentPath(commentApp, oldContentPath, newContentPath);

        // Both blocks have the same DOM ids: take the original out while creating the new one.
        const placeholder = document.createElement('div');
        child.element.replaceWith(placeholder);
        const elements = Array.from(this.sequenceContainer.get(0).children);
        let newChild;
        try {
          newChild = this._insert(blockDef, state, id, index, { collapsed });
          if (!isRendered(newChild.block)) {
            throw new Error('The block failed to render.');
          }
        } catch (error) {
          this._undoInsert(index, newChild, elements);
          placeholder.replaceWith(child.element);
          if (hasComments) moveContentPath(commentApp, newContentPath, oldContentPath);
          throw error;
        }
        placeholder.replaceWith(child.element);

        child.sequence.deleteBlock(child.index);
        // Unmount the editors of the original, which would still handle its comments.
        child.element
          .querySelectorAll('[data-draftail-editor-wrapper]')
          .forEach((wrapper) => window.ReactDOM.unmountComponentAtNode(wrapper));
        // The server only needs to know that the original is deleted.
        child.element.replaceChildren(child.deletedInput.get(0));
        return newChild;
      },

      /** Restore the sequence after an insertion that failed, wherever it stopped. */
      _undoInsert(index, child, elements) {
        if (child) {
          this.children.splice(index, 1);
          this.inserters.splice(index + 1, 1);
        }
        Array.from(this.sequenceContainer.get(0).children)
          .filter((element) => !elements.includes(element))
          .forEach((element) => element.remove());
        this.blockCounter -= 1;
        this.countInput.val(this.blockCounter);
        this.inserters.forEach((inserter, i) => inserter.setIndex(i));
        this.children.forEach((sibling, i) => {
          sibling.setIndex(i);
          if (i === 0) sibling.disableMoveUp();
          if (i === this.children.length - 1) sibling.disableMoveDown();
        });
        this.blockCountChanged();
      },
    });
  }
})();
