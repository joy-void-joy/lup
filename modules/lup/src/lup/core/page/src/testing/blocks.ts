// Blocks as fast-check draws them, for the page's promises: lines, Markdown, files' changes and folds, each with an
// id of its own among its siblings, folds nested a few deep.

import fc from "fast-check";

import type { Block, Diff, Fold, Line, Markdown } from "../generated/read";

/** Words as views answer them: a line break among them now and then, as `\r\n` or `\r` as well as `\n`, which a line shows as a space and a block of text breaks at. */
export const words = fc.string({ unit: fc.constantFrom("a", "b", "c", " ", "é", "\n", "\r"), maxLength: 12 });

export function line(id: string): fc.Arbitrary<Line> {
    return words.map((text) => ({
        block: "line",
        id,
        version: null,
        offers: [],
        reaches: null,
        sighted: null, standing: null,
        aside: [],
        home: null, beside: null,
        spans: [{ text, tone: "plain", when: null, apart: false, gauge: null, refers: null }],
    }));
}

/** A piece of a line of Markdown: plain words, or one of its constructs, whose marks the shell hides, or maths, which it draws over its LaTeX: a formula, a fence's `$$`, a price. */
const written = fc.constantFrom("a", "b c", " ", "\r\n", "*em*", "**strong**", "`code`", "[link](https://x.y)", "# ", "- ", "1. ", "~~gone~~", "\\*", "| a | bb |", "|---|---|", "$x^2$", "$$\\{y\\}$$", "$$", "$5");

/** A line of Markdown: a few of its pieces, or plain words. */
export const markdownLine = fc.oneof(words, fc.array(written, { maxLength: 5 }).map((pieces) => pieces.join("")));

export function markdown(id: string): fc.Arbitrary<Markdown> {
    return fc.array(markdownLine, { minLength: 1, maxLength: 3 }).map((lines) => ({
        block: "markdown",
        id,
        version: null,
        offers: [],
        reaches: null,
        sighted: null, standing: null,
        aside: [],
        home: null, beside: null,
        text: lines.join("\n"),
        tone: "plain",
        anchors: [],
        refers: [],
        macros: {},
    }));
}

/** A line of a file: a few, often alike, so a change keeps runs of them unchanged. */
const fileLine = fc.constantFrom("a", "b", "", "  c", "d é");

/** One edit a change makes to a file's lines: a line taken out, put in, or put in place of one, at a place drawn among them. */
const edit = fc.record({ at: fc.nat(), does: fc.constantFrom("remove", "add", "replace"), line: fileLine });

/** A file's change: lines a few edits change, its context drawn short, and a mark on one of its lines now and then. */
export function diff(id: string): fc.Arbitrary<Diff> {
    return fc
        .record({
            before: fc.array(fileLine, { maxLength: 16 }),
            edits: fc.array(edit, { maxLength: 3 }),
            context: fc.integer({ min: 0, max: 3 }),
            marked: fc.option(fc.integer({ min: 1, max: 16 }), { nil: null }),
        })
        .map(({ before, edits, context, marked }) => {
            const after = [...before];
            for (const each of edits) {
                const at = each.at % (after.length + 1);
                if (each.does === "add") {
                    after.splice(at, 0, each.line);
                } else if (at < after.length) {
                    after.splice(at, 1, ...(each.does === "replace" ? [each.line] : []));
                }
            }
            const text = (lines: string[]): string => lines.map((line) => `${line}\n`).join("");
            return {
                block: "diff",
                id,
                version: null,
                offers: [],
                reaches: null,
                sighted: null,
                standing: null,
                aside: [],
                home: null,
                beside: null,
                path: `${id}.py`,
                before: { kind: "text", text: text(before) },
                after: { kind: "text", text: text(after) },
                says: [],
                marks: marked === null ? [] : [{ kind: "held", says: "a mark", side: "after", first: marked, last: null }],
                context,
                open: null,
            };
        });
}

/** A fold of one of `kinds`, holding blocks nested `depth` deep at most. */
export function fold(id: string, depth: number, kinds: readonly string[] = ["note"]): fc.Arbitrary<Fold> {
    return fc.record({ summary: words, content: blocks(depth - 1, kinds), kind: fc.constantFrom(...kinds) }).map(({ summary, content, kind }) => ({
        block: "fold",
        id,
        version: null,
        offers: [],
        reaches: null,
        sighted: null, standing: null,
        aside: [],
        home: null, beside: null,
        kind,
        summary: [{ text: summary, tone: "plain", when: null, apart: false, gauge: null, refers: null }],
        open: null,
        content,
    }));
}

/** Blocks with ids of their own, files' changes among them, folds of `kinds` nested `depth` deep at most. */
export function blocks(depth: number, kinds: readonly string[] = ["note"]): fc.Arbitrary<Block[]> {
    return fc.array(fc.integer({ min: 0, max: depth > 0 ? 3 : 2 }), { maxLength: 5 }).chain((shapes) =>
        fc.tuple(
            ...shapes.map((shape, at): fc.Arbitrary<Block> => {
                const id = `b${at}`;
                return shape === 0 ? line(id) : shape === 1 ? markdown(id) : shape === 2 ? diff(id) : fold(id, depth, kinds);
            }),
        ),
    );
}

