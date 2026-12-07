// The shell: the document views answer, shown in an editor, folded, moved through and acted on by the keymap's
// commands. The core decides what's shown; the shell keeps what the operator does to it (what's open, where the
// cursor is) by each block's key, so a view answering again moves nothing they didn't move.

import { foldEffect, foldedRanges, foldState, unfoldEffect } from "@codemirror/language";
import { history } from "@codemirror/commands";
import { EditorState, Facet, Prec, StateEffect, StateField, Transaction, type ChangeSpec, type Extension, type Range } from "@codemirror/state";
import { Decoration, EditorView, ViewPlugin, WidgetType, drawSelection, highlightActiveLine, type DecorationSet, type ViewUpdate } from "@codemirror/view";
import { getCM, vim, Vim } from "@replit/codemirror-vim";

import type { Blocks, Comment, Delivered, Draft, Looks, Marked, Standing, Viewing } from "../generated/read";
import { Document, every, foldKind, foldRange, indentOf, mountedOf, nodeAt, offsetOf, opening, ownLines, section, viewKey, type Change, type Node } from "../document/tree";
import { fromCore, redrawn, standsInMargin } from "./annotations";
import { Comments } from "./comments";
import { Kinds } from "./looks";
import { glyphOf, Marks } from "./marks";
import { looksOf, type Look } from "./rows";
import { Sightings } from "./sighted";
import { markdown, unindented } from "./markdown";
import { sourced, sourcesOf } from "./sources";
import { standings } from "./palette";
import { framed } from "./frame";
import { Outline } from "./outline";
import { Panes } from "./panes";
import { told } from "./when";
import { tokensOf } from "./highlighted";
import { said, say, Window } from "./window";

/** Where views are read from and the draft is kept: the core, through the server, or the harness. */
export interface Source {
    /** Read `viewing`, and again each time what it shows changes, handing each answer to `answered`; return what stops it. */
    watch(viewing: Viewing, answered: (blocks: Blocks) => void): () => void;
    /** Keep `comment` in the draft, in place of the one of its id where there's one. */
    write(comment: Comment): void;
    /** Keep `marked` in the draft, in place of the mark of its id where there's one. */
    mark(marked: Marked): void;
    /** Say the block of id `block` of `viewing` has been on the operator's screen, so what being seen does runs. */
    seen(viewing: Viewing, block: string): void;
    /** Take the comment or mark of id `id` out of the draft. */
    erase(id: string): void;
    /** Send the draft. */
    send(): void;
    /**
     * Hand the draft to `drafted` as it stands, then each time another page or a send changes it, and what each send
     * delivered to `delivered`; return what stops it.
     */
    drafts(drafted: (draft: Draft) => void, delivered: (delivered: Delivered) => void): () => void;
    /** Hand the review of what the draft sends where to `reviewed` as it stands, then each time it changes; return what stops it. */
    reviews(reviewed: (review: Blocks) => void): () => void;
}

/** Where a shell is: the page's document's, or its window's, beside what else is drawn with it. */
export interface Placing {
    /** More of the editor: the page's look, its margin, its folds' placeholders, a window's own too. */
    readonly extensions?: readonly Extension[];
    /** The document's shell, where this one draws its window or its outline; none for the document's own, which takes comments. */
    readonly owner?: Shell | null;
    /** Where the document's outline goes, beside it; none for no outline. */
    readonly aside?: HTMLElement | null;
    /** What holds the page's panes, whose keys pane mode hears first, the outline beside the document; none for no pane mode, or for the layout's own (`panes`). */
    readonly page?: HTMLElement | null;
    /** Pane mode across a layout's panes, which every pane of it shares (`layout.ts`); none for the page's own around this shell, where it has one. */
    readonly panes?: Panes | null;
    /** Whether the line of keys is the page's, every pane of a layout drawing in it while the keys are in it, rather than this shell's alone. */
    readonly sharesKeys?: boolean;
    /** The dashboard's tabs, one for each layout, which `gt` and `gT` go between; none where it has none. */
    readonly tabs?: Tabbing | null;
    /** Told each time the cursor moves or what the document shows changes, as a pane following this one reads what's beside the cursor. */
    readonly moved?: (shell: Shell) => void;
    /** The header over the document, saying where its cursor is; none for no header. */
    readonly header?: HTMLElement | null;
    /** The line of keys under the document, saying what the keys do where the cursor of the pane the keys are in is; none for no line of keys. */
    readonly keys?: HTMLElement | null;
    /** More of the outline's own editor: how it's drawn, as the second lup's overview rows were. */
    readonly outlining?: readonly Extension[];
    /** Whether a line longer than the editor is wide wraps onto the next row; the outline's are cut, a row each. */
    readonly wraps?: boolean;
    /** How long, in milliseconds, a block shows before it counts as seen (`Sightings`); the document's own alone says any seen. */
    readonly dwell?: number;
}


/** The dashboard's tabs, one for each layout, which `gt` and `gT` go between. */
export interface Tabbing {
    /** Go to the next tab, from the last to the first. */
    next(): void;
    /** Go to the previous tab, from the first to the last. */
    previous(): void;
}

/** The shell's state, as its laws read it: a value of its own, which later events don't change. */
export interface ShellState {
    readonly mode: "normal" | "insert" | "visual";
    /** The line the cursor is on, from 1. */
    readonly line: number;
    /** The key of the block the cursor is in. */
    readonly at: string;
    /** The keys of the folds closed. */
    readonly closed: readonly string[];
    /** The keys of the folds chosen, in the order the document shows them. */
    readonly chosen: readonly string[];
    /** What the shell last said on its status line. */
    readonly said: string | null;
    /** Each comment laid out, by its node's key: what it says. */
    readonly comments: Readonly<Record<string, string>>;
    /** The key of the comment being written; none outside one. */
    readonly writing: string | null;
    readonly text: string;
}

/** The document's shell, in an editor of its own. */
export class Shell {
    readonly view: EditorView;
    readonly document: Document;
    readonly kinds: Kinds;
    readonly source: Source;
    readonly comments: Comments;
    /** The verbs marked on the document's blocks, waiting in the draft. */
    readonly marks: Marks;
    /** What of the document has been on the operator's screen long enough to count as seen; none for the window's and the outline's. */
    readonly sightings: Sightings | null;
    /** The document's shell, where this one draws its window; none for the document's own. */
    readonly owner: Shell | null;
    /** The page's window, under the document: none for a window's own shell. */
    readonly window: Window | null;
    /** The document's outline, beside it; none where the page has none. */
    readonly outline: Outline | null;
    /** Pane mode, moving between the page's panes; none where the page has none. */
    readonly panes: Panes | null;
    /** The dashboard's tabs, which `gt` and `gT` go between; none where it has none. */
    readonly tabs: Tabbing | null;
    /** The ids of the blocks marked, each fold summary of one drawn so: in the outline, the folds the document shows. */
    marked: ReadonlySet<string> = new Set();
    /** The ids of the parts of the draft a send is taking, which say so on their line until the send ends. */
    sending: ReadonlySet<string> = new Set();
    readonly #header: HTMLElement | null;
    readonly #keys: HTMLElement | null;
    /** Whether the line of keys is the page's, drawn by whichever pane the keys are in. */
    readonly #sharesKeys: boolean;
    /** Whether the shell is made: its editor's first updates come while it's being made, before there's a frame to say them in. */
    #made = false;
    /** The review of what the draft sends where, as the core last told it. */
    #review: Blocks = { blocks: [], summary: [], offers: [] };
    #stopReviews: () => void = () => {};
    /** Whether the operator opened or closed each fold, by its key: what they did, kept as views answer again. */
    readonly #opened = new Map<string, boolean>();
    /**
     * The folds a view opened, by their keys: kept open as it answers again without saying so, once what it opened them
     * to show has been seen among it, until the operator closes them or the view says they're closed.
     */
    readonly #viewOpened = new Set<string>();
    /** Each fold's view watched while it's open, by the fold's key: which view, whether it's answered yet, and what stops it. */
    readonly #watching = new Map<string, { view: string; answered: boolean; stop: () => void }>();
    /** The keys of the folds chosen, for an action to act on every one of. */
    #chosen: readonly string[] = [];
    /** Where the cursor was as the review was opened, to go back to as it's left. */
    #reviewing: number | null = null;
    readonly #stop: () => void;

    constructor(parent: Element, root: Viewing, looks: Looks, source: Source, placing: Placing = {}) {
        this.kinds = new Kinds(looks);
        this.source = source;
        this.owner = placing.owner ?? null;
        this.document = new Document(section("root", root, { blocks: [], summary: [], offers: [] }));
        this.comments = new Comments(this);
        this.marks = new Marks(this);
        this.sightings = this.owner === null ? new Sightings(this, placing.dwell ?? 1500) : null;
        this.#header = placing.header ?? null;
        this.#keys = placing.keys ?? null;
        this.#sharesKeys = placing.sharesKeys === true;
        this.tabs = placing.tabs ?? null;
        const extensions = placing.extensions ?? [];
        this.window =
            this.owner === null
                ? new Window(this, (body, given) => new Shell(body, { module: null, view: "window", given: {}, filled: [] }, looks, given, { extensions, owner: this }))
                : null;
        const aside = placing.aside ?? null;
        this.outline =
            this.owner === null && aside !== null
                ? new Outline(this, aside, (body, given) => {
                      const went = EditorView.updateListener.of((update) => {
                          if (update.selectionSet && update.view.hasFocus) {
                              this.outline?.went();
                          }
                      });
                      return new Shell(body, { module: null, view: "outline", given: {}, filled: [] }, looks, given, {
                          extensions: [...(placing.outlining ?? extensions), went],
                          owner: this,
                          wraps: false,
                      });
                  })
                : null;
        const shell = this;
        this.view = new EditorView({
            parent,
            state: EditorState.create({
                doc: "",
                extensions: [
                    // The tree follows what the operator types in a comment before anything drawn on it is drawn again:
                    // the plugins drawing the text, its margin and its decorations update in order, after this one.
                    Prec.highest(
                        ViewPlugin.define(() => ({
                            update(update: ViewUpdate): void {
                                shell.comments.changed(update);
                            },
                        })),
                    ),
                    vim(),
                    // vim hides the browser's own selection, and draws its visual mode's through this layer.
                    drawSelection(),
                    ...(placing.wraps === false ? [] : [EditorView.lineWrapping]),
                    EditorState.changeFilter.of((transaction) => transaction.annotation(fromCore) === true || shell.comments.allows(transaction)),
                    // vim's `u` and Ctrl+R undo and redo what the operator wrote and marked, never what views answered.
                    history(),
                    this.marks.extension(),
                    EditorState.transactionExtender.of((transaction) => (transaction.annotation(fromCore) === true ? { annotations: Transaction.addToHistory.of(false) } : null)),
                    // What's written in Markdown is read anew as the shell lays the text out, its tree already the text's.
                    EditorState.transactionExtender.of((transaction) =>
                        transaction.annotation(fromCore) === true && transaction.docChanged ? { effects: sourced.of(sourcesOf(shell.document.root)) } : null,
                    ),
                    markdown(),
                    EditorView.updateListener.of((update) => {
                        if (!shell.#made) {
                            return;
                        }
                        if (update.selectionSet) {
                            shell.outline?.followed();
                        }
                        if (update.selectionSet && !update.transactions.some((each) => each.annotation(fromCore) === true) && shell.#searched()) {
                            shell.#openOver(update.state.selection.main.head);
                        }
                        if (update.selectionSet || update.docChanged) {
                            placing.moved?.(shell);
                        }
                        if (update.viewportChanged || update.docChanged) {
                            shell.outline?.viewed();
                        }
                        if (update.viewportChanged || update.docChanged || update.transactions.some((each) => each.effects.some((effect) => effect.is(redrawn)))) {
                            shell.sightings?.viewed();
                        }
                        (shell.owner ?? shell).reframe();
                    }),
                    foldState,
                    said,
                    ...(this.window === null ? [] : [this.window.extension]),
                    drawing,
                    shells.of(shell),
                    ...(this.owner === null ? [] : [highlightActiveLine()]),
                    ...extensions,
                ],
            }),
        });
        this.comments.start();
        this.marks.start();
        let inserting = false;
        // A key leading others, as Space, and the command it begins ending, say again what the keys do.
        getCM(this.view)?.on("vim-keypress", () => {
            (this.owner ?? this).reframe();
        });
        getCM(this.view)?.on("vim-command-done", () => {
            (this.owner ?? this).reframe();
        });
        getCM(this.view)?.on("vim-mode-change", (event: { mode: string }) => {
            const was = inserting;
            inserting = event.mode === "insert" || event.mode === "replace";
            if (was && !inserting) {
                // An indentation nothing was typed after goes as the writing ends, in the comment it was typed in.
                const emptied = unindented(this.view.state, this.view.state.selection.main.head);
                if (emptied !== null) {
                    this.view.dispatch(emptied);
                }
            }
            this.comments.moded(event.mode);
            (this.owner ?? this).reframe();
        });
        const page = placing.page ?? null;
        this.panes =
            this.owner !== null
                ? null
                : (placing.panes ??
                  (page === null ? null : new Panes(page, () => [this.outline === null ? [] : [this.outline.shell], [this]].filter((column) => column.length > 0))));
        if (this.window !== null) {
            const window = this.window;
            this.#stopReviews = source.reviews((review) => {
                this.#review = review;
                window.reviewed(review);
            });
        }
        this.#made = true;
        this.#stop = source.watch(root, (blocks) => {
            this.answered("root", blocks);
        });
    }

    /** Stop reading every view, and leave the page. */
    destroy(): void {
        this.window?.close();
        this.outline?.shell.destroy();
        this.#stopReviews();
        this.comments.destroy();
        this.marks.destroy();
        this.sightings?.destroy();
        this.#stop();
        for (const watched of this.#watching.values()) {
            watched.stop();
        }
        this.view.destroy();
    }

    /** Put what the view of the section keyed `key` answered in its place. */
    answered(key: string, blocks: Blocks): void {
        const at = this.#cursorPlace();
        const changes = this.document.replace(key, blocks);
        this.#apply(changes, key, at);
    }

    /**
     * Return where the cursor is, as a view answering again keeps it: the innermost node holding it, and how far into
     * that node's text it is; none in visual mode, whose selection vim keeps itself.
     */
    #cursorPlace(): { node: Node; offset: number } | null {
        const vimState = getCM(this.view)?.state.vim as { visualMode?: boolean } | undefined;
        if (vimState?.visualMode === true) {
            return null;
        }
        const head = this.view.state.selection.main.head;
        const node = nodeAt(this.document.root, head);
        return { node, offset: head - offsetOf(node) };
    }

    /**
     * Put `changes` to the text, which a view answering again under the section keyed `key` made, in the editor, and
     * keep the cursor where it was (`at`): in the node it was in, as far into it, where the answer left that node, so
     * a block arriving before it, or a change above it, never moves it into another; a comment being written whose
     * block moved is laid out under it again, and the cursor goes back into it.
     */
    #apply(changes: Change[], key: string, at: { node: Node; offset: number } | null): void {
        this.#chosen = this.#chosen.filter((chosen) => {
            const node = this.document.node(chosen);
            return node !== null && foldKind(node) !== null;
        });
        const placed = (): number | null => {
            const kept = at === null ? null : this.document.node(at.node.key);
            return kept === null || at === null ? null : offsetOf(kept) + Math.min(at.offset, kept.size);
        };
        const head = placed();
        this.view.dispatch({
            changes: changes as ChangeSpec[],
            ...(head === null ? {} : { selection: { anchor: head } }),
            annotations: fromCore.of(true),
        });
        const node = this.document.node(key);
        if (node !== null) {
            this.#settle([node]);
        }
        this.comments.laid();
        const after = placed();
        if (after !== null && after !== this.view.state.selection.main.head) {
            this.view.dispatch({ selection: { anchor: after }, annotations: fromCore.of(true) });
        }
    }

    /**
     * Fold or unfold each fold in `nodes` as the operator left it, else as its view says or said (`isOpen`), else as
     * its kind says, in one transaction; and read what each open fold that shows reads as it opens, and stop reading
     * what a fold closed, or hidden under one, or gone from the document read: every read of a view is the server's
     * work, again and again.
     */
    #settle(nodes: readonly Node[]): void {
        for (const [key, watched] of [...this.#watching]) {
            if (this.document.node(key) === null) {
                watched.stop();
                this.#watching.delete(key);
            }
        }
        const effects = [];
        const closed = new Map<string, { from: number; to: number }>();
        foldedRanges(this.view.state).between(0, this.view.state.doc.length, (from, to) => {
            closed.set(`${from}:${to}`, { from, to });
        });
        // Each node once, in the order the text shows them, so the folds closed go to the editor in order, however many
        // of `nodes` hold one another, as a selection holding a fold and one inside it does.
        const unique = new Map(nodes.flatMap(every).map((node) => [node.key, node]));
        const placed = [...unique.values()].map((node) => ({ node, start: offsetOf(node) })).sort((one, other) => one.start - other.start);
        for (const { node: each, start } of placed) {
            const range = foldRange(each, start);
            const said = each.block !== null && "open" in each.block ? each.block.open : null;
            if (said === true) {
                this.#viewOpened.add(each.key);
            } else if (said === false) {
                this.#viewOpened.delete(each.key);
            }
            const open = this.isOpen(each);
            const reads = open && this.shows(each) ? opening(each) : null;
            const watched = this.#watching.get(each.key);
            if (reads === null && watched !== undefined) {
                // What it read stays under it as last answered, and is read afresh as it opens again.
                watched.stop();
                this.#watching.delete(each.key);
            }
            // A fold reading another view than it did, or whose answer its view laid out again without, reads afresh.
            if (reads !== null && (watched === undefined || watched.view !== viewKey(reads) || (watched.answered && mountedOf(each) === null))) {
                watched?.stop();
                this.#read(each.key, reads);
            }
            if (range === null) {
                continue;
            }
            const folded = closed.has(`${range.from}:${range.to}`);
            if (open && folded) {
                effects.push(unfoldEffect.of({ from: range.from, to: range.to }));
            } else if (!open && !folded) {
                effects.push(foldEffect.of({ from: range.from, to: range.to }));
            }
        }
        this.view.dispatch({ effects: [...effects, redrawn.of(null)], annotations: fromCore.of(true) });
        this.outline?.laid();
    }

    /**
     * Say whether the fold `node` is open: as the operator left it, else as its view says, else open where its view
     * opened it before, else as its kind says.
     */
    isOpen(node: Node): boolean {
        const kind = foldKind(node);
        if (kind === null) {
            return true;
        }
        const set = node.block !== null && "open" in node.block ? node.block.open : null;
        return this.#opened.get(node.key) ?? set ?? (this.#viewOpened.has(node.key) || this.kinds.startsOpen(kind));
    }

    /**
     * Say whether vim's last move of the cursor was a search's: `/` or `?` and Enter, `n`, `N`, `*` or `#`, none of
     * the shell's commands run since.
     */
    #searched(): boolean {
        // @replit/codemirror-vim 6.4.0, its core 0.1.0, seen 2026-12-07: each of those moves the cursor through the
        // motion named `findNext`, which vim keeps as its state's `lastMotion` until its next motion or action.
        const vim = getCM(this.view)?.state.vim as { lastMotion?: { readonly name: string } | null } | undefined;
        return vim?.lastMotion?.name === "findNext";
    }

    /**
     * Open each closed fold a search took the cursor inside of, as vim's `foldopen` opens one for a search: the editor
     * shows a fold the cursor comes to rest inside as open, and the shell's folds follow it. vim's other motions open
     * none, as `G` may leave the cursor in one.
     */
    #openOver(head: number): void {
        const over: string[] = [];
        for (let at: Node | null = nodeAt(this.document.root, head); at !== null; at = at.parent) {
            const range = foldKind(at) === null || this.isOpen(at) ? null : foldRange(at, offsetOf(at));
            // Inside it as the editor reads a fold the cursor touches: past its summary line, before its end.
            if (range !== null && range.from < head && head < range.to) {
                over.push(at.key);
            }
        }
        if (over.length > 0) {
            // The editor takes no transaction while it tells of one, so the folds open once it's told.
            queueMicrotask(() => {
                this.fold(over, true);
            });
        }
    }

    /** Read what the fold keyed `key` reads as it opens, and keep it under the fold, answered again as it changes. */
    #read(key: string, viewing: Viewing): void {
        let stop = (): void => {};
        const watched = {
            view: viewKey(viewing),
            answered: false,
            stop: () => {
                stop();
            },
        };
        this.#watching.set(key, watched);
        stop = this.source.watch(viewing, (blocks) => {
            watched.answered = true;
            const fold = this.document.node(key);
            const mounted = fold === null ? null : mountedOf(fold);
            if (mounted?.viewing !== undefined && mounted.viewing !== null && viewKey(mounted.viewing) === viewKey(viewing)) {
                this.answered(mounted.key, blocks);
            } else {
                const at = this.#cursorPlace();
                this.#apply(this.document.mount(key, viewing, blocks), key, at);
            }
        });
    }

    /** Open or close the fold keyed `key`, as the operator does; toggle it where `open` is none. */
    toggle(key: string, open?: boolean): void {
        const node = this.document.node(key);
        if (node !== null && foldKind(node) !== null) {
            this.fold([key], open ?? !this.isOpen(node));
        }
    }

    /** Open every fold `keys` names, or close every one, as the operator does, in one transaction. */
    fold(keys: readonly string[], open: boolean): void {
        const nodes = keys.flatMap((key) => {
            const node = this.document.node(key);
            return node === null || foldKind(node) === null ? [] : [node];
        });
        for (const node of nodes) {
            this.#opened.set(node.key, open);
        }
        this.#settle(nodes);
    }

    /** Return the keys of the folds chosen, in the order the document shows them. */
    chosen(): readonly string[] {
        return this.#chosen;
    }

    /** Choose the folds of `keys`, in place of what was chosen; none chooses nothing. */
    choose(keys: readonly string[]): void {
        const wanted = new Set(keys);
        this.#chosen = every(this.document.root)
            .filter((node) => wanted.has(node.key) && foldKind(node) !== null)
            .map((node) => node.key);
        this.view.dispatch({ effects: redrawn.of(null) });
    }

    /** Say `text` on the status line, or clear it. */
    say(text: string | null): void {
        this.view.dispatch({ effects: say.of(text) });
    }

    /**
     * Put the cursor at `position` and bring it into view, through vim's own cursor where vim runs, which a key's
     * command otherwise puts back where vim last left it once the command is done.
     */
    go(position: number): void {
        const at = Math.min(position, this.view.state.doc.length);
        const cm = getCM(this.view);
        if (cm === null) {
            this.view.dispatch({ selection: { anchor: at }, scrollIntoView: true });
            return;
        }
        cm.setCursor(cm.posFromIndex(at));
        this.view.dispatch({ effects: EditorView.scrollIntoView(at) });
    }

    /** Say again, in the frame around the document, where its cursor is and what the keys do in the pane they're in. */
    reframe(): void {
        if (!this.#made || (this.#header === null && this.#keys === null)) {
            return;
        }
        const panes = [this, this.window?.shell() ?? null, this.outline?.shell ?? null].filter((each): each is Shell => each !== null);
        const keyed = panes.find((each) => each.view.hasFocus) ?? null;
        framed(this, this.#header, null);
        // A layout's line of keys says what they do in the pane they're in, so only that pane draws it.
        if (keyed !== null || !this.#sharesKeys) {
            framed(keyed ?? this, null, this.#keys);
        }
    }

    /** Return the review of what the draft sends where, as the core last told it. */
    review(): Blocks {
        return this.#review;
    }

    /** Return the id of the line block the cursor is on; none where it's on another kind of block. */
    lineId(): string | null {
        const node = nodeAt(this.document.root, this.view.state.selection.main.head);
        return node.block?.block === "line" ? node.block.id : null;
    }

    /**
     * Return the range vim's visual mode selects, from the first selected line's start to the last's end; none outside
     * visual mode.
     */
    visual(): { from: number; to: number } | null {
        const vimState = getCM(this.view)?.state.vim as { visualMode?: boolean } | undefined;
        if (vimState?.visualMode !== true) {
            return null;
        }
        const { from, to } = this.view.state.selection.main;
        const doc = this.view.state.doc;
        return { from: doc.lineAt(from).from, to: doc.lineAt(Math.max(from, to - 1)).to };
    }

    /**
     * Return each block whose first line `range` holds and that shows, under no closed fold, outermost first: what a
     * selection acts on, never what it passes over hidden.
     */
    blocksIn(range: { from: number; to: number }): Node[] {
        return every(this.document.root).filter((node) => {
            if (node.block === null || node.lines === 0) {
                return false;
            }
            const start = offsetOf(node);
            return start >= range.from && start <= range.to && this.shows(node);
        });
    }

    /** Say whether `node` shows: whether no closed fold holds it. */
    shows(node: Node): boolean {
        return this.hiding(node) === null;
    }

    /** Return the outermost closed fold holding `node`, whose summary line is where it reads as; none where it shows. */
    hiding(node: Node): Node | null {
        let outermost: Node | null = null;
        for (let at = node.parent; at !== null; at = at.parent) {
            if (foldKind(at) !== null && !this.isOpen(at)) {
                outermost = at;
            }
        }
        return outermost;
    }

    /** Leave vim's visual mode, the cursor where it is. */
    unselect(): void {
        const cm = getCM(this.view);
        const vimState = cm?.state.vim as { visualMode?: boolean } | undefined;
        if (cm !== null && vimState?.visualMode === true) {
            Vim.handleKey(cm, "<Esc>", "mapping");
        }
    }

    /** Return the innermost fold the cursor is in, of the kind named `kind` where one is named. */
    foldAt(kind?: string): Node | null {
        let node: Node | null = nodeAt(this.document.root, this.view.state.selection.main.head);
        while (node !== null) {
            const own = foldKind(node);
            if (own !== null && (kind === undefined || own === kind)) {
                return node;
            }
            node = node.parent;
        }
        return null;
    }

    /**
     * Open every fold whose kind's level is `level` or shallower, or close every one at `level` or deeper, as `zr` and
     * `zm` do; every fold where no level is given, as `zR` and `zM` do.
     */
    level(open: boolean, level?: number): void {
        for (const node of every(this.document.root)) {
            const kind = foldKind(node);
            const at = kind === null ? undefined : (this.kinds.folds.get(kind)?.level ?? 0);
            if (at !== undefined && (level === undefined || (open ? at <= level : at >= level))) {
                this.#opened.set(node.key, open);
            }
        }
        this.#settle([this.document.root]);
    }

    /** Return the shell's state, as a law reads it. */
    state(): ShellState {
        const vimState = getCM(this.view)?.state.vim as { insertMode?: boolean; visualMode?: boolean } | undefined;
        const head = this.view.state.selection.main.head;
        const closed: string[] = [];
        for (const node of every(this.document.root)) {
            if (foldKind(node) !== null && !this.isOpen(node)) {
                closed.push(node.key);
            }
        }
        return {
            mode: vimState?.insertMode === true ? "insert" : vimState?.visualMode === true ? "visual" : "normal",
            line: this.view.state.doc.lineAt(head).number,
            at: nodeAt(this.document.root, head).key,
            closed,
            chosen: this.#chosen,
            said: this.view.state.field(said),
            comments: Object.fromEntries(every(this.document.root).flatMap((node) => (node.kind === "comment" ? [[node.key, node.head.join("\n")]] : []))),
            writing: (() => {
                const id = this.comments.writing();
                return id === null ? null : `comment:${id}`;
            })(),
            text: this.view.state.doc.toString(),
        };
    }
}

/** Say whether `node` is one of the nodes keyed in `keys`, or under one. */
function within(node: Node, keys: ReadonlySet<string>): boolean {
    let at: Node | null = node;
    while (at !== null) {
        if (keys.has(at.key)) {
            return true;
        }
        at = at.parent;
    }
    return false;
}

/** How a block stands for the operator, drawn before its first line: its glyph, in its meaning's colour. */
class Stands extends WidgetType {
    constructor(readonly standing: Standing) {
        super();
    }

    override eq(other: Stands): boolean {
        return other.standing === this.standing;
    }

    override toDOM(): HTMLElement {
        const glyph = document.createElement("span");
        glyph.className = `lup-standing lup-standing-${this.standing}`;
        glyph.textContent = `${standings[this.standing]} `;
        glyph.style.color = `var(--lup-${this.standing})`;
        glyph.title = this.standing;
        return glyph;
    }
}

/** A closed run of a file's unchanged lines, said on its first line's row: how many, and their numbers. */
class Unchanged extends WidgetType {
    constructor(readonly said: string) {
        super();
    }

    override eq(other: Unchanged): boolean {
        return other.said === this.said;
    }

    override toDOM(): HTMLElement {
        const said = document.createElement("span");
        said.className = "lup-unchanged";
        said.textContent = this.said;
        return said;
    }
}

/** A verb's glyph at the start of the line it marks, in what the operator does' colour, as the second lup drew a box ticked. */
class Marking extends WidgetType {
    constructor(readonly glyph: string) {
        super();
    }

    override eq(other: Marking): boolean {
        return other.glyph === this.glyph;
    }

    override toDOM(): HTMLElement {
        const drawn = document.createElement("span");
        drawn.className = "lup-marking";
        drawn.textContent = `${this.glyph} `;
        return drawn;
    }
}

/** What a verb marked on a block will do at the send, after its first line, and why the last send kept it, where it did: drawn apart from the line, so its striking through doesn't reach it. */
class Acting extends WidgetType {
    constructor(
        readonly does: string,
        readonly reason: string | null,
    ) {
        super();
    }

    override eq(other: Acting): boolean {
        return other.does === this.does && other.reason === this.reason;
    }

    override toDOM(): HTMLElement {
        const said = document.createElement("span");
        said.className = this.reason === null ? "lup-acting" : "lup-acting lup-acting-kept";
        said.textContent = `  ${this.does}${this.reason === null ? "" : `  ◂ ${this.reason}`}`;
        return said;
    }
}

/** What a block says aside, after its first line, set back: what names it beyond what its line says, as its text form says it there. */
class Aside extends WidgetType {
    constructor(readonly text: string) {
        super();
    }

    override eq(other: Aside): boolean {
        return other.text === this.text;
    }

    override toDOM(): HTMLElement {
        const said = document.createElement("span");
        said.className = "lup-aside";
        said.textContent = `  ${this.text}`;
        return said;
    }
}

/** A span that ticks, drawn as it says now in place of what it said as its view was answered, in its tone. */
class Ticks extends WidgetType {
    constructor(
        readonly text: string,
        readonly className: string,
        readonly colour: string | null,
    ) {
        super();
    }

    override eq(other: Ticks): boolean {
        return other.text === this.text && other.className === this.className && other.colour === this.colour;
    }

    override toDOM(): HTMLElement {
        const said = document.createElement("span");
        said.className = this.className;
        said.textContent = this.text;
        if (this.colour !== null) {
            said.style.color = `var(--lup-${this.colour})`;
        }
        return said;
    }
}

/** How often, in milliseconds, what ticks is said again. */
const TICK = 30_000;

/** The shell an editor shows, for the keymap's commands to find it by its editor. */
export const shells = Facet.define<Shell, Shell | null>({ combine: (values) => values[0] ?? null });

/** Draws what the text doesn't say: how deep each line sits, a fold's summary in its kind's colour, each span in its tone. */
const drawing = ViewPlugin.fromClass(
    class {
        decorations: DecorationSet;
        /** What says again, every so often, what ticks: the time since a moment, as the page says it now. */
        readonly #ticking: ReturnType<typeof setInterval>;

        constructor(view: EditorView) {
            this.decorations = this.drawn(view);
            this.#ticking = setInterval(() => {
                view.dispatch({ effects: redrawn.of(null) });
            }, TICK);
        }

        update(update: ViewUpdate): void {
            if (update.docChanged || update.viewportChanged || update.transactions.some((each) => each.effects.some((effect) => effect.is(redrawn)))) {
                this.decorations = this.drawn(update.view);
            }
        }

        destroy(): void {
            clearInterval(this.#ticking);
        }

        drawn(view: EditorView): DecorationSet {
            const shell = view.state.facet(shells);
            if (shell === null) {
                return Decoration.none;
            }
            const now = Date.now();
            const ranges: Range<Decoration>[] = [];
            const chosen = new Set(shell.chosen());
            // How each line of a file shows, by where it starts, worked out once for each file a line of is drawn.
            const filed = new Map<Node, ReadonlyMap<number, Look | null>>();
            const fileLook = (node: Node, from: number): Look | null => {
                if (node.block === null) {
                    return null;
                }
                let looks = filed.get(node);
                if (looks === undefined) {
                    const each = looksOf(node.block, shell.kinds.marks) ?? [];
                    looks = new Map(ownLines(node).map((placed, at) => [placed.from, each[at] ?? null]));
                    filed.set(node, looks);
                }
                return looks.get(from) ?? null;
            };
            for (const { from, to } of view.visibleRanges) {
                let position = from;
                while (position <= to) {
                    const line = view.state.doc.lineAt(position);
                    const node = nodeAt(shell.document.root, line.from);
                    const kind = foldKind(node);
                    const start = offsetOf(node);
                    // A run of a file's unchanged lines reads as the file's lines, its first no summary of it.
                    const heading = kind !== null && node.kind !== "lines" && start === line.from;
                    const classes = ["lup-line", `lup-${node.kind}`];
                    const attributes: Record<string, string> = {};
                    if (node.kind === "comment" && start === line.from) {
                        const told = shell.comments.said(node.key);
                        if (told !== null) {
                            classes.push("lup-comment-first");
                            attributes["data-to"] = `to ${told.to}${told.held ? " · kept back" : ""}${told.sending ? " · sending…" : ""}`;
                            const said = told.reason ?? (told.outdated ? "outdated: the lines it quotes changed" : null);
                            if (said !== null) {
                                attributes["data-said"] = said;
                            }
                        }
                    }
                    if (heading) {
                        classes.push("lup-summary", `lup-kind-${kind}`, ...(shell.kinds.folds.get(kind)?.ruled === true ? ["lup-ruled"] : []));
                    }
                    const stood = start === line.from ? (node.block?.standing ?? null) : null;
                    if (stood !== null) {
                        classes.push(`lup-stands-${stood}`);
                    }
                    if (chosen.size > 0 && within(node, chosen)) {
                        classes.push("lup-chosen");
                    }
                    if (heading && node.block !== null && shell.marked.has(node.block.id)) {
                        classes.push("lup-marked");
                    }
                    const verb = start === line.from && node.block !== null ? shell.marks.on(node) : null;
                    if (verb !== null) {
                        classes.push("lup-verb", `lup-verb-${verb.offer.verb}`, ...(verb.held ? ["lup-verb-held"] : []));
                        attributes["data-verb"] = `⏎ ${verb.offer.says}${verb.held ? " (held back)" : ""}${shell.sending.has(verb.id) ? " · sending…" : ""}`;
                        if (verb.reason !== null) {
                            attributes["data-said"] = verb.reason;
                        }
                        ranges.push(Decoration.widget({ widget: new Marking(glyphOf(verb.offer.verb)), side: -1 }).range(line.from));
                        ranges.push(Decoration.widget({ widget: new Acting(attributes["data-verb"], verb.reason), side: 2 }).range(line.to));
                    }
                    // A file's line, its own or one of a run of its unchanged lines, numbered in a gutter of its own,
                    // with how the change takes it, as the second lup's review had it.
                    const file = node.kind === "lines" ? node.parent : node;
                    const look = file !== null && (file.block?.block === "diff" || file.block?.block === "code") ? fileLook(file, line.from) : null;
                    if (look !== null && look.change !== "same") {
                        classes.push(`lup-${look.change}`);
                    }
                    if (look !== null && file?.block != null) {
                        // Its tokens, by its file's language, on the side of the file it's on.
                        for (const token of tokensOf(file.block, look.change === "removed" ? "before" : "after", look.number)) {
                            if (line.from + token.to <= line.to) {
                                ranges.push(Decoration.mark({ class: token.classes }).range(line.from + token.from, line.from + token.to));
                            }
                        }
                    }
                    if (look !== null) {
                        classes.push("lup-code-row");
                        attributes["data-gutter"] = `${String(look.number).padStart(5)} ${look.change === "added" ? "+" : look.change === "removed" ? "−" : " "} `;
                    }
                    // A closed run of unchanged lines says so on a line of its own, in place of its first line.
                    if (look !== null && node.kind === "lines" && start === line.from && !shell.isOpen(node)) {
                        const last = look.number + node.lines - 1;
                        attributes["data-gutter"] = " ".repeat(8);
                        ranges.push(Decoration.replace({ widget: new Unchanged(`${node.lines} unchanged ${node.lines === 1 ? "line" : "lines"}, ${look.number}–${last}`) }).range(line.from, line.to));
                    }
                    if (look?.mark != null) {
                        classes.push("lup-mark");
                        if (look.mark.says !== null) {
                            attributes["data-mark"] = look.mark.says;
                        }
                    }
                    const colour =
                        heading && kind !== null
                            ? shell.kinds.folds.get(kind)?.colour
                            : node.block?.block === "markdown"
                              ? (shell.kinds.colour(node.block.tone) ?? undefined)
                              : undefined;
                    ranges.push(
                        Decoration.line({
                            attributes: {
                                ...attributes,
                                class: classes.join(" "),
                                style: `--lup-depth: ${indentOf(node)};${colour === undefined ? "" : ` --lup-fold: var(--lup-${colour});`}${look?.mark == null ? "" : ` --lup-marked: var(--lup-${look.mark.colour});`}`,
                            },
                        }).range(line.from),
                    );
                    const standing = start === line.from && !view.state.facet(standsInMargin) ? (node.block?.standing ?? null) : null;
                    if (standing !== null) {
                        ranges.push(Decoration.widget({ widget: new Stands(standing), side: -1 }).range(line.from));
                    }
                    const aside = start === line.from ? (node.block?.aside ?? []).map((span) => told(span, now)).filter((text) => text !== "") : [];
                    if (aside.length > 0) {
                        ranges.push(Decoration.widget({ widget: new Aside(aside.join(" · ")), side: 1 }).range(line.to));
                    }
                    const spans =
                        node.block?.block === "line" ? node.block.spans : heading && node.block?.block === "fold" ? node.block.summary : [];
                    let at = line.from;
                    for (const span of spans) {
                        const tone = shell.kinds.colour(span.tone ?? "plain");
                        const weight = shell.kinds.weight(span.tone ?? "plain");
                        const className = `lup-tone${weight === null ? "" : ` lup-${weight}`}${shell.kinds.slanted(span.tone ?? "plain") ? " lup-slanted" : ""}`;
                        if (span.when !== null) {
                            // What ticks shows as it says now, over what it said as its view was answered.
                            const widget = new Ticks(told(span, now), className, tone);
                            ranges.push(
                                span.text.length > 0
                                    ? Decoration.replace({ widget }).range(at, at + span.text.length)
                                    : Decoration.widget({ widget, side: 1 }).range(at),
                            );
                        } else if (span.text.length > 0) {
                            ranges.push(
                                Decoration.mark({
                                    class: className,
                                    attributes: tone === null ? {} : { style: `color: var(--lup-${tone})` },
                                }).range(at, at + span.text.length),
                            );
                        }
                        at += span.text.length;
                    }
                    position = line.to + 1;
                }
            }
            for (const quoted of shell.comments.quoted()) {
                ranges.push(Decoration.mark({ class: "lup-quoted" }).range(quoted.from, quoted.to));
            }
            return Decoration.set(ranges, true);
        }
    },
    { decorations: (plugin) => plugin.decorations },
);

/** The editor's look, the second lup's: Normal mode's cursor a block in the focus colour, Insert mode's a bar in the
 * text's; the selection lightening what's under it; each line set in by how deep it sits; a fold's summary in its kind's
 * colour, a party's a band across in it; the margin's letters and bars in their columns. */
export const look = EditorView.theme(
    {
        "&": { height: "100%", backgroundColor: "var(--lup-bg)", color: "var(--lup-fg)", fontSize: "var(--lup-fs)" },
        "&.cm-focused": { outline: "none" },
        ".cm-scroller": { fontFamily: "var(--lup-mono)", lineHeight: "var(--lup-lh)" },
        ".cm-content": { padding: "0", caretColor: "var(--lup-focus)" },
        ".cm-cursor": { borderLeft: "2px solid var(--lup-fg)" },
        ".cm-fat-cursor": { background: "var(--lup-focus) !important", color: "var(--lup-bg) !important" },
        "&.cm-focused .cm-fat-cursor": { outline: "none" },
        // A cursor shows only where the keys go: the outline's and the window's, the document's too, hide once the
        // keys are elsewhere, the line their cursor is on marked in their stead.
        "&:not(.cm-focused) .cm-cursorLayer, &:not(.cm-focused) .cm-vimCursorLayer": { visibility: "hidden" },
        ".cm-activeLine": { background: "color-mix(in srgb, var(--lup-selection) 60%, transparent)" },
        ".cm-selectionBackground, &.cm-focused .cm-selectionBackground, .cm-selectionLayer .cm-selectionBackground": {
            background: "var(--lup-selection) !important",
        },
        ".cm-selectionLayer": { zIndex: "1 !important", mixBlendMode: "lighten", pointerEvents: "none" },
        ".cm-content ::selection": { color: "currentColor" },
        ".lup-line": { paddingLeft: "calc(var(--lup-depth) * 2ch + 1ch)" },
        ".lup-summary": { color: "var(--lup-fold, var(--lup-fg))", fontWeight: "700" },
        ".lup-markdown": { color: "var(--lup-fold, var(--lup-fg))" },
        // A party's band keeps its kind's colour however it stands, as the second lup's agents' banners did: how it
        // stands is its glyph's and what its line says.
        // A fold of a kind that's ruled, as an inbox item, set apart from what's before it by a rule in its kind's
        // colour and a little room, as the second lup headed an item.
        ".lup-line.lup-summary.lup-ruled": {
            borderTop: "1px solid color-mix(in srgb, var(--lup-fold) 40%, var(--lup-bg))",
            paddingTop: "4px",
        },
        // A party under another, a subagent under who spawned them, on a lighter band, so it reads as inside theirs.
        ".lup-line.lup-summary.lup-kind-party": {
            color: "var(--lup-fold)",
            background: "color-mix(in srgb, var(--lup-fold) calc(14% + var(--lup-depth) * 8%), var(--lup-bg))",
            borderTop: "1px solid var(--lup-fold)",
            boxShadow: "inset 4px 0 0 var(--lup-fold)",
        },
        ".lup-bold": { fontWeight: "700" },
        ".lup-slanted": { fontStyle: "italic" },
        ".lup-aside": { color: "var(--lup-muted)", fontWeight: "400", fontStyle: "normal" },
        ".lup-dim": { opacity: "0.7" },
        // Code, as the second lup highlighted it: keywords purple, strings cyan, numbers orange, types light blue,
        // definitions in the link's blue, comments muted and slanted, what's wrong red.
        ".tok-keyword, .tok-modifier": { color: "var(--lup-purple)" },
        ".tok-string, .tok-string2, .tok-inserted": { color: "var(--lup-cyan)" },
        ".tok-number, .tok-bool, .tok-atom": { color: "var(--lup-orange)" },
        ".tok-comment, .tok-punctuation": { color: "var(--lup-muted)" },
        ".tok-comment": { fontStyle: "italic" },
        ".tok-typeName, .tok-className, .tok-namespace": { color: "var(--lup-info)" },
        ".tok-definition, .tok-variableName2, .tok-macroName": { color: "var(--lup-link)" },
        ".tok-invalid, .tok-deleted": { color: "var(--lup-err)" },
        // Markdown, in a block and a comment (`markdown.ts`): headings, strong, emphasis and links as such; code in
        // the colour of strings, each line of a block of it barred; a construct's marks, where they show, muted, as a
        // quote's and a list's always are; and a table's cells padded by what's drawn beside them, muted as its pipes.
        ".tok-heading": { color: "var(--lup-orange)", fontWeight: "700" },
        ".tok-strong": { fontWeight: "700" },
        ".tok-emphasis": { fontStyle: "italic" },
        ".tok-link, .tok-url": { color: "var(--lup-link)", textDecoration: "underline" },
        ".tok-monospace": { color: "var(--lup-cyan)" },
        ".tok-processingInstruction, .tok-labelName, .tok-contentSeparator, .tok-quote, .tok-meta": { color: "var(--lup-muted)" },
        ".tok-strikethrough": { textDecoration: "line-through" },
        ".lup-line.lup-md-code": { boxShadow: "inset 2px 0 0 var(--lup-muted)" },
        ".lup-md-pad": { whiteSpace: "pre", color: "var(--lup-muted)" },
        ".cm-gutters": { background: "var(--lup-bg)", border: "0" },
        ".lup-margin": { width: "calc(2px + var(--lup-columns) * var(--lup-column))", borderRight: "1px solid var(--lup-rule)" },
        ".lup-margin .cm-gutterElement": { position: "relative", padding: "0" },
        ".lup-rails": { position: "absolute", inset: "0" },
        ".lup-rail, .lup-letter": { "--lup-left": "calc(1px + var(--lup-at) * var(--lup-column))" },
        ".lup-rail": {
            position: "absolute",
            top: "0",
            bottom: "0",
            left: "calc(var(--lup-left) + var(--lup-column) / 2 - 1px)",
            width: "2px",
            background: "currentColor",
            opacity: "0.4",
        },
        ".lup-rail.lup-bright": { opacity: "1" },
        ".lup-rail.lup-last": { bottom: "3px" },
        ".lup-letter": {
            position: "absolute",
            top: "1px",
            left: "var(--lup-left)",
            width: "var(--lup-column)",
            height: "calc(var(--lup-lh) - 2px)",
            lineHeight: "calc(var(--lup-lh) - 2px)",
            textAlign: "center",
            fontWeight: "700",
            cursor: "pointer",
        },
        ".lup-letter.lup-closed": { boxShadow: "inset 0 0 0 1px currentColor" },
        ".lup-stands": {
            position: "absolute",
            top: "0",
            left: "1px",
            width: "var(--lup-column)",
            textAlign: "center",
            lineHeight: "var(--lup-lh)",
        },
        ".lup-stands.lup-standing-waiting": { fontWeight: "700" },
        // How a block stands, across its first line as the second lup's review drew it: what's new barred, keeping its
        // kind's colour; what waits on the operator and what's held back tinted and in the colour of how it stands;
        // what's done set back.
        ".lup-line.lup-stands-new": { boxShadow: "inset 3px 0 0 var(--lup-new)" },
        ".lup-line.lup-stands-waiting": { color: "var(--lup-waiting)", background: "color-mix(in srgb, var(--lup-waiting) 14%, var(--lup-bg))" },
        ".lup-line.lup-stands-held": { color: "var(--lup-held)", background: "color-mix(in srgb, var(--lup-held) 12%, var(--lup-bg))" },
        ".lup-line.lup-stands-done": { color: "var(--lup-done)", opacity: "0.6" },
        ".lup-letter.lup-drafted": { textDecoration: "underline 2px var(--lup-comment)", textUnderlineOffset: "2px" },
        ".lup-line.lup-chosen": { background: "var(--lup-selection)" },
        ".lup-line.lup-comment": {
            color: "var(--lup-comment)",
            background: "var(--lup-float)",
            boxShadow: "inset 2px 0 0 var(--lup-comment)",
        },
        ".lup-comment-first::before": { content: '"» "', color: "var(--lup-muted)" },
        // A file's lines: what a change adds and what it removes, each tinted and barred; what a mark covers barred and
        // tinted in its kind's colour, what it says at its first line's end.
        // A file's lines, numbered in a gutter of their own with how the change takes each, a line that wraps going
        // on under its text rather than under its number; a closed run of unchanged lines said on its own row.
        ".lup-line.lup-code-row": {
            paddingLeft: "calc(var(--lup-depth) * 2ch + 1ch + 8ch)",
            textIndent: "-8ch",
        },
        ".lup-line.lup-code-row::before": {
            content: "attr(data-gutter)",
            display: "inline-block",
            width: "8ch",
            textIndent: "0",
            whiteSpace: "pre",
            color: "var(--lup-muted)",
            opacity: "0.7",
        },
        ".lup-line.lup-code-row.lup-added::before": { color: "var(--lup-ok)", opacity: "1" },
        ".lup-line.lup-code-row.lup-removed::before": { color: "var(--lup-err)", opacity: "1" },
        ".lup-unchanged": { color: "var(--lup-muted)", fontStyle: "italic" },
        ".lup-line.lup-added": { background: "var(--lup-add-bg)", boxShadow: "inset 3px 0 0 var(--lup-ok)" },
        ".lup-line.lup-removed": { background: "var(--lup-del-bg)", boxShadow: "inset 3px 0 0 var(--lup-err)" },
        ".lup-line.lup-mark": {
            background: "color-mix(in srgb, var(--lup-marked) 14%, var(--lup-bg))",
            boxShadow: "inset 3px 0 0 var(--lup-marked)",
        },
        ".lup-line.lup-mark[data-mark]::after": { content: '"  " attr(data-mark)', color: "var(--lup-marked)", fontWeight: "700" },
        // A verb marked on a block, at its first line's end: what the send will do, in what the operator wrote's colour.
        // A verb marked on a block, as the second lup drew one: its glyph at the line's start and what the send will
        // do at its end, in what the operator does' colour; the line between struck through and set back, in the error
        // colour where it's declined; held back, dotted and dimmer.
        ".lup-acting": { color: "var(--lup-comment)", fontWeight: "700", display: "inline-block", textDecoration: "none", whiteSpace: "pre" },
        ".lup-acting.lup-acting-kept": { color: "var(--lup-trouble)" },
        ".lup-line.lup-verb": { textDecoration: "line-through 2px var(--lup-muted)" },
        ".lup-line.lup-verb-decline": { textDecorationColor: "var(--lup-err)" },
        ".lup-line.lup-verb-held": { textDecorationStyle: "dotted", opacity: "0.5" },
        ".lup-marking": { color: "var(--lup-comment)", fontWeight: "700", display: "inline-block", textDecoration: "none" },
        ".lup-standing-waiting": { fontWeight: "700" },
        ".lup-quoted": { textDecoration: "underline 2px var(--lup-comment)", textUnderlineOffset: "3px" },
        ".lup-placeholder .lup-counted": { color: "var(--lup-comment)" },
        ".lup-comment-first::after": { content: '"  " attr(data-to)', color: "var(--lup-muted)", fontStyle: "italic" },
        ".lup-comment-first[data-said]::after": {
            content: '"  " attr(data-to) "  ◂ " attr(data-said)',
            color: "var(--lup-trouble)",
            fontStyle: "italic",
        },
        ".lup-status": { padding: "0 1ch", borderTop: "1px solid var(--lup-border)", color: "var(--lup-fg)" },
        ".lup-window": { borderTop: "1px solid var(--lup-border)", display: "flex", flexDirection: "column", height: "40vh" },
        ".lup-window-title": { padding: "0 1ch", background: "var(--lup-float)", color: "var(--lup-muted)" },
        ".lup-window-body": { flex: "1", minHeight: "0" },
        ".cm-panels": { background: "var(--lup-float)", color: "var(--lup-fg)" },
        ".cm-panels-bottom": { borderTop: "0" },
        ".lup-placeholder": { border: "1px solid currentColor", padding: "0 0.5ch", marginLeft: "1ch", cursor: "pointer", display: "inline-block", textDecoration: "none" },
        // What a click opens says so under the pointer, as the second lup's did.
        ".lup-placeholder:hover, .lup-letter:hover": { textDecoration: "underline", background: "var(--lup-float)" },
    },
    { dark: true },
);

/**
 * The outline's look, over the document's, as the second lup's overview rows were: a row a fold, set in by how deep it
 * is past a column of how it stands, in its kind's colour, or how it stands, no band, no tint and no margin; a party
 * bold, the rest not; the folds the document shows on screen with a bar beside them, and the one its cursor is in
 * highlighted.
 */
export const overview = EditorView.theme({
    // A row a fold, cut where the pane ends rather than wrapped, with room between rows.
    ".cm-scroller": { overflowX: "hidden" },
    ".cm-content": { width: "100%" },
    ".cm-line": { overflow: "hidden", textOverflow: "ellipsis", paddingTop: "2px", paddingBottom: "2px" },
    // Each row's glyph in a column of its own before its text, kept empty where it has none, so the rows of a depth
    // line up and each depth is set in from the one above it.
    ".cm-line.lup-line": { paddingLeft: "calc(var(--lup-depth) * 2ch + 3ch)" },
    ".lup-standing": { display: "inline-block", width: "2ch", marginLeft: "-2ch" },
    ".lup-line.lup-summary": { fontWeight: "400" },
    ".lup-line.lup-summary:not(.lup-kind-party) .lup-bold": { fontWeight: "400" },
    ".lup-line.lup-stands-new, .lup-line.lup-stands-waiting, .lup-line.lup-stands-held": { background: "none", boxShadow: "none" },
    // Over the document's look, whichever of the two the page puts first: a party's row is no band, and a row the
    // document shows on screen is barred, a party's too.
    ".cm-line.lup-line.lup-summary.lup-ruled": { borderTop: "none", paddingTop: "2px" },
    ".cm-line.lup-line.lup-summary.lup-kind-party": { color: "var(--lup-fold)", background: "none", borderTop: "none", boxShadow: "none", fontWeight: "700" },
    ".cm-line.lup-line.lup-summary.lup-marked": { boxShadow: "inset 3px 0 0 var(--lup-border)", background: "var(--lup-float)" },
    ".cm-line.cm-activeLine": { background: "var(--lup-selection)" },
});
