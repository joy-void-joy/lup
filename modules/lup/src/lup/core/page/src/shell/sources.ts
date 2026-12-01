// The stretches of the editor's text written in Markdown, each read on its own (`Source`): a block's own lines, the
// comments under them left out, so a table or a list goes on past them; or one comment. They come from the document's
// tree as the shell lays it out (`sourcesOf`), and are carried through what the operator types until it's laid out
// again (`sources`). Markdown's parser reads each (`markdown.ts`), and what's drawn of it, its maths among it
// (`maths.ts`), is found in the tree it's read into (`rootOf`).

import { StateEffect, StateField, type ChangeDesc, type EditorState } from "@codemirror/state";
import type { SyntaxNode, Tree } from "@lezer/common";

import { every, offsetOf, ownLines, type Node } from "../document/tree";

/** A stretch of the editor's text: from its start to its end. */
export interface Span {
    readonly from: number;
    readonly to: number;
}

/** A stretch of the text written in Markdown, read as one: a block's own lines, the comments under them left out; or one comment, which may be edited. */
export interface Source extends Span {
    readonly kind: "text" | "comment";
    /** The stretches it's read from, in the text's order, each ending after its line break: a block's lines, or the comment whole. */
    readonly lines: readonly Span[];
    /** The TeX macros its maths is drawn with: its block's, or, for a comment, those of the block it's written under. */
    readonly macros: Readonly<Record<string, string>>;
}

/**
 * Return what's written in Markdown in the document under `root`, as it's laid out: each `Markdown` block's own lines,
 * each ending after its line break, and each comment whole; none past the text's end, `root`'s size.
 */
export function sourcesOf(root: Node): Source[] {
    const end = root.size;
    const clamped = (span: Span): Span => ({ from: Math.min(span.from, end), to: Math.min(span.to, end) });
    return every(root).flatMap((node): Source[] => {
        if (node.lines === 0) {
            return [];
        }
        if (node.kind === "comment") {
            const from = offsetOf(node);
            const whole = clamped({ from, to: from + node.size });
            const under = node.parent?.block;
            return [{ kind: "comment", ...whole, lines: [whole], macros: under?.block === "markdown" ? under.macros : {} }];
        }
        if (node.block?.block !== "markdown") {
            return [];
        }
        const lines = ownLines(node).map((line) => clamped({ from: line.from, to: line.to + 1 }));
        const first = lines[0];
        const last = lines.at(-1);
        return first === undefined || last === undefined ? [] : [{ kind: "text", from: first.from, to: last.to, lines, macros: node.block.macros }];
    });
}

/** Sets the sources of the text as it's laid out: in the transaction that lays it out, since the text is parsed in that transaction, by the sources it holds. */
export const sourced = StateEffect.define<readonly Source[]>();

/** Return `span` carried through `changes`: what's typed at its end goes into a comment (`grows`), and out of a block's text, whose end belongs to the comment under it. */
function carried(span: Span, changes: ChangeDesc, grows: boolean): Span {
    return { from: changes.mapPos(span.from, -1), to: changes.mapPos(span.to, grows ? 1 : -1) };
}

/** The sources of the text as it's laid out, each carried with the text's changes until it's laid out again. */
export const sources = StateField.define<readonly Source[]>({
    create: () => [],
    update: (value, transaction) => {
        const set = transaction.effects.findLast((each) => each.is(sourced));
        if (set !== undefined) {
            return set.value as readonly Source[];
        }
        if (!transaction.docChanged) {
            return value;
        }
        return value.map((each) => ({
            ...each,
            ...carried(each, transaction.changes, each.kind === "comment"),
            lines: each.lines.map((line) => carried(line, transaction.changes, each.kind === "comment")),
        }));
    },
});

/** Return the comment the position `at` of `state` is in; none where it's in none. */
export function commentAt(state: EditorState, at: number): Source | null {
    return state.field(sources, false)?.find((each) => each.kind === "comment" && at >= each.from && at <= each.to) ?? null;
}

/** Return the Markdown tree's root of `each`, in `tree`, where it's been read; none before it has. */
export function rootOf(tree: Tree, each: Source): SyntaxNode | null {
    const first = each.lines[0];
    if (first === undefined) {
        return null;
    }
    let node: SyntaxNode | null = tree.topNode;
    while (node !== null && node.name !== "Document") {
        node = node.enter(first.from, 1);
    }
    return node;
}
