// Maths in Markdown, drawn by KaTeX over the LaTeX it's written in. Markdown's parser learns it (`syntax`): `$…$`
// inline, by pandoc's rule, so "$5 and $10" stays text; `$$…$$` for display maths, inline or as a fence, a line
// starting with `$$` that nothing closes on it running to the line that ends with the closing `$$`, so no line of an
// `align` is read as a list; and GitHub's ```math fence. A backslash escapes the character after it, so `\$` is a
// dollar. Nothing in a formula is read as Markdown: `\{`, `*` and `_` stay as written.
//
// Each formula is drawn in place of its source (`drawn`), the editor's text staying the LaTeX, so a selection, a yank
// and a comment's quote take it as written. Its LaTeX shows where the cursor is in it, to be read and a part of it
// selected; in a comment, every formula on the cursor's line shows as written, as its marks do; and a formula with a
// comment written between its lines shows as written while the comment is there, since a comment stays under the lines
// it quotes. A formula is drawn with its source's macros (`Source.macros`), each formula on its own, so what one defines
// reaches no other. KaTeX runs without `trust`: the commands that reach outside a formula (`\href`, `\includegraphics`,
// `\htmlStyle`) draw as their source, in the colour of what's wrong, so what an agent writes never makes the page fetch
// an address or lay something over it.

import { syntaxTree } from "@codemirror/language";
import { StateField, type EditorState, type Extension, type Range, type Text } from "@codemirror/state";
import { Decoration, EditorView, WidgetType, type DecorationSet } from "@codemirror/view";
import type { SyntaxNode, SyntaxNodeRef, Tree } from "@lezer/common";
import { tags } from "@lezer/highlight";
import type { BlockContext, BlockParser, Element, InlineContext, InlineParser, Line, MarkdownConfig } from "@lezer/markdown";
import katex from "katex";
import "katex/dist/katex.min.css";

import { colours } from "./palette";
import { commentAt, sources, type Source, type Span } from "./sources";

const DOLLAR = 36;
const BACKSLASH = 92;

/** Say whether `code`, a character's, is a space, a tab or a line break, or past the text's edge (-1). */
function blank(code: number): boolean {
    return code === 32 || code === 9 || code === 10 || code === 13 || code === -1;
}

/** Say whether `code`, a character's, is a digit. */
function digit(code: number): boolean {
    return code >= 48 && code <= 57;
}

/** Return where the first `$$` of `text` from `from` on is, a backslash escaping the character after it; -1 where there's none. */
function doubled(text: string, from: number): number {
    for (let at = from; at < text.length; at++) {
        const code = text.charCodeAt(at);
        if (code === BACKSLASH) {
            at++;
        } else if (code === DOLLAR && text.charCodeAt(at + 1) === DOLLAR) {
            return at;
        }
    }
    return -1;
}

/** Return where the `$$` that ends `text`, spaces after it aside, is, from `from` on, unescaped; -1 where it doesn't end with one. */
function ending(text: string, from: number): number {
    let end = text.length;
    while (end > from && blank(text.charCodeAt(end - 1))) {
        end--;
    }
    const at = end - 2;
    if (at < from || text.charCodeAt(at) !== DOLLAR || text.charCodeAt(at + 1) !== DOLLAR) {
        return -1;
    }
    let escapes = 0;
    while (at - escapes - 1 >= from && text.charCodeAt(at - escapes - 1) === BACKSLASH) {
        escapes++;
    }
    return escapes % 2 === 0 ? at : -1;
}

/**
 * `$…$` and `$$…$$` within a paragraph. `$` opens inline maths where what follows isn't a space, and the first `$` after
 * it closes it where what's before that isn't a space and what's after isn't a digit, as pandoc reads them; `$$` opens
 * display maths, which the next `$$` closes. A backslash escapes the character after it, so `\$` closes nothing.
 */
const inline: InlineParser = {
    name: "Maths",
    parse(cx: InlineContext, next: number, pos: number): number {
        if (next !== DOLLAR) {
            return -1;
        }
        const display = cx.char(pos + 1) === DOLLAR;
        const open = pos + (display ? 2 : 1);
        if (!display && blank(cx.char(open))) {
            return -1;
        }
        for (let at = open; at < cx.end; at++) {
            const code = cx.char(at);
            if (code === BACKSLASH) {
                at++;
                continue;
            }
            if (code !== DOLLAR) {
                continue;
            }
            if (display) {
                if (cx.char(at + 1) !== DOLLAR) {
                    continue;
                }
                return at === open ? -1 : cx.addElement(cx.elt("DisplayMath", pos, at + 2, [cx.elt("MathMark", pos, open), cx.elt("MathMark", at, at + 2)]));
            }
            if (blank(cx.char(at - 1)) || digit(cx.char(at + 1))) {
                continue;
            }
            return cx.addElement(cx.elt("InlineMath", pos, at + 1, [cx.elt("MathMark", pos, open), cx.elt("MathMark", at, at + 1)]));
        }
        return -1;
    },
};

/** Return where the `$$` of `line` opening display maths as a fence ends, in its text: a line starting with `$$`, indented less than code is, with nothing closing it on the line; -1 where it opens none. */
function fenced(line: Line): number {
    if (line.indent - line.baseIndent >= 4 || line.next !== DOLLAR || line.text.charCodeAt(line.pos + 1) !== DOLLAR) {
        return -1;
    }
    const end = line.pos + 2;
    return doubled(line.text, end) < 0 ? end : -1;
}

/**
 * How many of the blocks around a line's first it goes on in, as `@lezer/markdown`'s own fences read it to stop where
 * a quote or a list they're in ends: it keeps the count on each line without declaring it.
 */
function depthOf(line: Line): number {
    return (line as Line & { readonly depth: number }).depth;
}

/**
 * Display maths as a fence: from a line starting with `$$` that nothing closes on it, through the line ending with the
 * closing `$$`, or the end of what it's in where none does. What's between is maths, whatever it starts with, each
 * line's a `MathText`. It ends a paragraph above it, as a code fence does.
 */
const block: BlockParser = {
    name: "BlockMath",
    after: "FencedCode",
    parse(cx: BlockContext, line: Line): boolean {
        const opened = fenced(line);
        if (opened < 0) {
            return false;
        }
        const from = cx.lineStart + line.pos;
        const children: Element[] = [cx.elt("MathMark", from, cx.lineStart + opened)];
        const text = (start: number, end: number) => {
            if (end > start) {
                children.push(cx.elt("MathText", cx.lineStart + start, cx.lineStart + end));
            }
        };
        text(line.skipSpace(opened), line.text.length);
        let closed = false;
        while (!closed && cx.nextLine()) {
            if (depthOf(line) < cx.depth) {
                break;
            }
            children.push(...line.markers);
            const close = ending(line.text, line.basePos);
            text(line.basePos, close < 0 ? line.text.length : close);
            if (close >= 0) {
                children.push(cx.elt("MathMark", cx.lineStart + close, cx.lineStart + close + 2));
                closed = true;
            }
        }
        if (closed) {
            cx.nextLine();
        }
        cx.addElement(cx.elt("BlockMath", from, cx.prevLineEnd(), children));
        return true;
    },
    endLeaf: (_, line) => fenced(line) >= 0,
};

/** Maths, as Markdown's parser reads it: `$…$` and `$$…$$` within a paragraph, and `$$` as a fence. */
export const syntax: MarkdownConfig = {
    defineNodes: [
        { name: "InlineMath" },
        { name: "DisplayMath" },
        { name: "BlockMath", block: true },
        { name: "MathMark", style: tags.processingInstruction },
        { name: "MathText" },
    ],
    parseInline: [inline],
    parseBlock: [block],
};

/** A formula, where it's written: its LaTeX, and whether it's display maths, drawn on lines of its own. */
export interface Formula extends Span {
    readonly tex: string;
    readonly display: boolean;
}

/** Return `node`'s children named `name`, said in order, joined by line breaks. */
function joined(node: SyntaxNode, name: string, doc: Text): string {
    return node
        .getChildren(name)
        .map((each) => doc.sliceString(each.from, each.to))
        .join("\n");
}

/** The nodes of maths Markdown's parser reads with `syntax`. */
const MATHS = new Set(["InlineMath", "DisplayMath", "BlockMath"]);

/** Say whether `node`, read from `doc`, is maths: a formula `syntax` reads, or a ```math fence. Nothing in it is drawn as Markdown, its marks and its fence's bars among it. */
export function isMaths(node: SyntaxNodeRef, doc: Text): boolean {
    if (MATHS.has(node.name)) {
        return true;
    }
    const info = node.name === "FencedCode" ? node.node.getChild("CodeInfo") : null;
    return info !== null && doc.sliceString(info.from, info.to) === "math";
}

/** Return the LaTeX `node` writes, read from `doc`, where it's maths (`isMaths`): between its marks, a fence's lines, or a ```math fence's code; none where it's no maths. */
function texOf(node: SyntaxNode, doc: Text): string | null {
    if (!isMaths(node, doc)) {
        return null;
    }
    const marks = node.getChildren("MathMark");
    const first = marks[0];
    const last = marks.at(-1);
    switch (node.name) {
        case "InlineMath":
        case "DisplayMath":
            return first === undefined || last === undefined || first === last ? null : doc.sliceString(first.to, last.from);
        case "BlockMath":
            return joined(node, "MathText", doc);
        default:
            return joined(node, "CodeText", doc);
    }
}

/** Return the formula `node` is, read from `doc`; none where it's no maths, or maths saying nothing, as a fence just opened. */
function formulaOf(node: SyntaxNode, doc: Text): Formula | null {
    const tex = texOf(node, doc);
    return tex === null || tex.trim() === "" ? null : { from: node.from, to: node.to, tex, display: node.name !== "InlineMath" };
}

/** Each Markdown tree's formulas as last found in it, from where the tree starts, so a source read as it was is never searched again. */
const found = new WeakMap<Tree, readonly Formula[]>();

/** Return the formulas in the Markdown tree under `root`, read from `doc`, in order. */
export function formulasIn(root: SyntaxNode, doc: Text): Formula[] {
    const tree = root.tree;
    const known = tree === null ? undefined : found.get(tree);
    if (known !== undefined) {
        return known.map((each) => ({ ...each, from: each.from + root.from, to: each.to + root.from }));
    }
    const made: Formula[] = [];
    root.cursor().iterate((node) => {
        const formula = formulaOf(node.node, doc);
        if (formula !== null) {
            made.push(formula);
        }
        return formula === null && node.name !== "FencedCode" && node.name !== "CodeBlock";
    });
    if (tree !== null) {
        found.set(
            tree,
            made.map((each) => ({ ...each, from: each.from - root.from, to: each.to - root.from })),
        );
    }
    return made;
}

/** A formula where the text has it, with the source it's written in and whether a comment is written between its lines. */
interface Placed extends Formula {
    readonly source: Source;
    readonly holding: boolean;
}

/**
 * Return each formula of `state`'s text, as far as it's read: in each source, found in its Markdown tree. The sources
 * are walked once through the text's tree, a block's comments in it after it, each source's tree entered where its
 * first line is.
 */
function placedIn(state: EditorState): Placed[] {
    const all = state.field(sources, false) ?? [];
    const comments = all.filter((each) => each.kind === "comment");
    const byStart = new Map(all.map((each) => [each.from, each]));
    const placed: Placed[] = [];
    const walk = (node: SyntaxNode | null) => {
        for (let child = node; child !== null; child = child.nextSibling) {
            const source = byStart.get(child.from);
            const first = source?.lines[0];
            if (source !== undefined && first !== undefined) {
                let root: SyntaxNode | null = child;
                while (root !== null && root.name !== "Document") {
                    root = root.enter(first.from, 1);
                }
                for (const formula of root === null ? [] : formulasIn(root, state.doc)) {
                    const holding = comments.some((each) => each.from > formula.from && each.to < formula.to);
                    placed.push({ ...formula, source, holding });
                }
            }
            walk(child.firstChild);
        }
    };
    walk(syntaxTree(state).topNode.firstChild);
    return placed;
}

/** Say whether `formula` shows as written in `state`: holding a comment, holding the cursor, or, in a comment, on the cursor's line. */
function written(formula: Placed, state: EditorState): boolean {
    const head = state.selection.main.head;
    if (formula.holding || (head >= formula.from && head < formula.to)) {
        return true;
    }
    const comment = commentAt(state, head);
    if (comment === null || comment.from !== formula.source.from) {
        return false;
    }
    const line = state.doc.lineAt(head);
    return formula.from <= line.to && formula.to >= line.from;
}

/** A formula drawn by KaTeX, with its source's macros; a click on it puts the cursor in it, where its LaTeX shows. */
class Drawing extends WidgetType {
    readonly #key: string;

    constructor(
        readonly formula: Formula,
        readonly macros: Readonly<Record<string, string>>,
    ) {
        super();
        this.#key = JSON.stringify([formula.tex, formula.display, macros]);
    }

    override eq(other: Drawing): boolean {
        return other.#key === this.#key;
    }

    override toDOM(view: EditorView): HTMLElement {
        const made = document.createElement("span");
        made.className = this.formula.display ? "lup-maths lup-maths-display" : "lup-maths";
        try {
            // KaTeX's markup as a string, its server-side rendering, rather than `katex.render`, which refuses a page
            // with no doctype, as the promises' page is: the markup is KaTeX's own, the formula's text escaped in it.
            made.innerHTML = katex.renderToString(this.formula.tex, {
                displayMode: this.formula.display,
                throwOnError: false,
                errorColor: colours.err,
                macros: { ...this.macros },
                strict: "ignore",
                trust: false,
            });
        } catch (failed) {
            made.textContent = this.formula.tex;
            made.title = String(failed);
            made.classList.add("lup-maths-wrong");
        }
        made.addEventListener("mousedown", (event) => {
            event.preventDefault();
            view.dispatch({ selection: { anchor: view.posAtDOM(made) } });
            view.focus();
        });
        return made;
    }

    override ignoreEvent(): boolean {
        return true;
    }
}

/** What's drawn of the text's maths: each formula, which of them show as written, by where they start, and the decorations drawing the rest. */
interface Drawn {
    readonly formulas: readonly Placed[];
    readonly written: string;
    readonly decorations: DecorationSet;
}

/** Return what's drawn of `formulas` in `state`: each but those shown as written replaced by its drawing. */
function drawnOf(formulas: readonly Placed[], state: EditorState): Drawn {
    const shown = new Set(formulas.filter((each) => written(each, state)));
    const ranges: Range<Decoration>[] = formulas
        .filter((each) => !shown.has(each) && each.to > each.from)
        .map((each) => Decoration.replace({ widget: new Drawing(each, each.source.macros) }).range(each.from, each.to));
    return { formulas, written: [...shown].map((each) => each.from).join(" "), decorations: Decoration.set(ranges, true) };
}

/**
 * The text's maths, drawn: found again as the text is read anew or laid out anew, and drawn again as the cursor moves
 * into or out of a formula. A state field rather than a plugin, since a formula on lines of its own replaces their line
 * breaks, which only decorations the state holds may.
 */
const drawn = StateField.define<Drawn>({
    create: (state) => drawnOf(placedIn(state), state),
    update: (value, transaction) => {
        const reread = syntaxTree(transaction.startState) !== syntaxTree(transaction.state);
        const relaid = transaction.startState.field(sources, false) !== transaction.state.field(sources, false);
        if (reread || relaid) {
            return drawnOf(placedIn(transaction.state), transaction.state);
        }
        if (transaction.selection === undefined) {
            return value;
        }
        const now = drawnOf(value.formulas, transaction.state);
        return now.written === value.written ? value : now;
    },
    provide: (field) => EditorView.decorations.from(field, (value) => value.decorations),
});

/** Return each formula of `state`'s text, and whether it's drawn or shows as written. */
export function formulas(state: EditorState): (Formula & { readonly drawn: boolean })[] {
    return (state.field(drawn, false)?.formulas ?? []).map((each) => ({ from: each.from, to: each.to, tex: each.tex, display: each.display, drawn: !written(each, state) }));
}

/** KaTeX's maths sized to sit in the document's rows, display maths set apart by less than a paper sets it. */
const look = EditorView.baseTheme({
    ".lup-maths .katex": { fontSize: "1.1em" },
    ".lup-maths .katex-display": { margin: "0.25em 0" },
    ".lup-maths-wrong": { color: colours.err },
});

/** Return the editor's maths drawn: what the text's formulas are, and what's drawn of them. */
export function maths(): Extension {
    return [drawn, look];
}
