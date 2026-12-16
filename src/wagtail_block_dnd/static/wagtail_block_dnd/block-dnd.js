/*
 * Drag a StreamField block into any StreamBlock or ListBlock of the form that can hold it.
 *
 * This is a backport of a change proposed to Wagtail (see upstream/ in the repository): the
 * methods have the names and the bodies they have there. Once Wagtail has them, only
 * `matchLabels` below is still needed.
 */
(() => {
  const { StreamBlock } = window.wagtailStreamField.blocks;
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
        const available = target.childBlockDefs.map(({ name }) => name);
        return (state?.columns || []).every(({ type }) => available.includes(type));
      }

      // FieldBlock and StaticBlock
      return hasAllFormats(source.widget?.options, target.widget?.options);
    };

    /* ── CommentApp ───────────────────────────────────────────────────────────── */

    /** Move the comments of a content path, and of everything under it, to another one. */
    const moveContentPath = (commentApp, oldContentPath, newContentPath) => {
      commentApp.store
        .getState()
        .comments.comments.forEach(({ contentpath, localId }) => {
          if (
            contentpath === oldContentPath ||
            contentpath.startsWith(`${oldContentPath}.`)
          ) {
            commentApp.store.dispatch({
              type: 'update-comment',
              commentId: localId,
              update: {
                contentpath: newContentPath + contentpath.slice(oldContentPath.length),
                // The field at the new content path will provide its own annotation.
                annotation: null,
              },
            });
          }
        });
    };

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

    /** The child being dragged, its state, and its definition in each sequence it was tried in. */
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

    /**
     * While dragging, expand a collapsed block when the pointer rests on it, if the dragged
     * block has a place inside.
     */
    const expandOnHover = ({ clientX, clientY }) => {
      const panel = document
        .elementFromPoint(clientX, clientY)
        ?.closest('[data-panel]');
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
          // Swap with a block halfway through it, so the sequences inside it can be reached.
          invertSwap: true,
          // Only drag blocks, not insertion controls or the hidden leftovers of deleted blocks.
          draggable: '[data-streamfield-child]:not([aria-hidden])',
          onStart: ({ item }) => {
            const child = this.children.find(({ element }) => element === item);
            dragged = { child, state: child.block.getState(), blockDefs: new Map() };
            toggleDropZones(true);
            // Capture these events, as Sortable stops their propagation.
            document.addEventListener('dragover', expandOnHover, true);
            document.addEventListener('pointermove', expandOnHover, true);
          },
          onMove: ({ related }, { clientY }) => {
            if (!getExpandableToggle(related)) return true;
            // Keep the middle of the block to rest on it: only swap close to its edges.
            const { top, height } = related.getBoundingClientRect();
            return Math.abs((clientY - top) / height - 0.5) > 0.25;
          },
          onEnd: ({ to, newDraggableIndex }) => {
            const { child, hovered } = dragged;
            clearTimeout(hovered?.timeout);
            toggleDropZones(false);
            document.removeEventListener('dragover', expandOnHover, true);
            document.removeEventListener('pointermove', expandOnHover, true);

            if (to === container) {
              this.moveBlock(child.index, newDraggableIndex);
            } else {
              // Sortable moved the element, but the block has to be created again: put it back.
              $(child.element).insertAfter(this.inserters[child.index].element);
              const sequence = sequences.get(to);
              sequence.receiveBlock(
                child,
                newDraggableIndex,
                dragged.blockDefs.get(sequence),
              );
            }
            dragged = null;
          },
        };
        Object.entries(options).forEach(([name, value]) => {
          this.sortable.option(name, value);
        });
      },

      _canReceiveDragged() {
        if (!dragged) return false;
        const { child, state, blockDefs } = dragged;
        if (!blockDefs.has(this)) {
          blockDefs.set(this, this.getBlockDefForChild(child, state));
        }
        return !!blockDefs.get(this);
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
        return this.getBlockGroups()
          .flatMap(([, blockDefs]) => blockDefs)
          .find(
            (blockDef) =>
              this.isSameType(child, blockDef) &&
              isCompatible(child.blockDef, blockDef, state),
          );
      },

      /**
       * Move a child of another sequence into this one.
       *
       * The names of form fields depend on the sequence, so the block is created again from
       * its state, with the same id, and the original is marked as deleted.
       */
      receiveBlock(child, index, blockDef = this.getBlockDefForChild(child)) {
        const state = child.block.getState();
        const oldContentPath = child.getContentPath();
        const collapsed =
          child.toggleElement.getAttribute('aria-expanded') === 'false';

        // Both blocks have the same DOM ids: take the original out while creating the new one.
        const placeholder = document.createElement('div');
        child.element.replaceWith(placeholder);
        let newChild;
        try {
          newChild = this._insert(
            blockDef,
            state,
            child.id || crypto.randomUUID(),
            index,
            { collapsed },
          );
        } finally {
          placeholder.replaceWith(child.element);
        }

        const newContentPath = newChild.getContentPath();
        const commentApp = window.comments?.commentApp;
        if (oldContentPath && newContentPath && commentApp) {
          moveContentPath(commentApp, oldContentPath, newContentPath);
        }
        child.sequence.deleteBlock(child.index);
        // The server only needs to know that the original is deleted.
        child.element.replaceChildren(child.deletedInput.get(0));
        return newChild;
      },
    });
  }
})();
