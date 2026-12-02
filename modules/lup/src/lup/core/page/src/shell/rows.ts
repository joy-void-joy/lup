// How each line of a file a block shows (a `Diff`'s change, a `Code`'s text) is drawn: a line a change adds tinted and
// barred in one colour, a line it removes in another, and a stretch a mark covers barred and tinted in its kind's
// colour, what it says at its first line's end (`Mark`, `MarkKind`). Worked out once for each block the views answer,
// since matching a change's two sides costs a pass over both.

import type { Block, Mark, MarkKind } from "../generated/read";
import { linesOf, rowsOf, type Row } from "../document/tree";

/** How one line of a file shows: how the change takes it, and the mark covering it, where one does. */
export interface Look {
    readonly change: Row["change"];
    /** The mark covering it, its kind's colour, and, on its first line, what it says; none where none covers it. */
    readonly mark: { readonly colour: string; readonly says: string | null } | null;
}

/** A line of a file, numbered on each side it's on. */
interface Numbered {
    readonly change: Row["change"];
    readonly before: number | null;
    readonly after: number | null;
}

/** Each file block's lines, by the block, as they were worked out. */
const worked = new WeakMap<Block, readonly Numbered[]>();

/** Return a file block's lines, numbered from 1 on each side they're on: a change's rows, or a file's lines as they stand; none for any other block. */
function numbered(block: Block): readonly Numbered[] | null {
    if (block.block !== "diff" && block.block !== "code") {
        return null;
    }
    const known = worked.get(block);
    if (known !== undefined) {
        return known;
    }
    const rows: Row["change"][] =
        block.block === "diff" ? rowsOf(block).map((row) => row.change) : linesOf(block.text).map(() => "same");
    let before = 0;
    let after = 0;
    const lines = rows.map((change) => {
        before += change === "added" ? 0 : 1;
        after += change === "removed" ? 0 : 1;
        return { change, before: change === "added" ? null : before, after: change === "removed" ? null : after };
    });
    worked.set(block, lines);
    return lines;
}

/** Return the mark of `marks` covering a line numbered so on each side, and whether it's the mark's first line; none where none covers it. */
function covering(marks: readonly Mark[], line: Numbered): { mark: Mark; first: boolean } | null {
    for (const mark of marks) {
        const number = mark.side === "before" ? line.before : line.after;
        if (number !== null && number >= mark.first && number <= (mark.last ?? mark.first)) {
            return { mark, first: number === mark.first };
        }
    }
    return null;
}

/**
 * Return how each of a file block's own lines shows, its header first, which shows as no line of the file; none for a
 * block that shows no file. `kinds` are the mark kinds declared, by name.
 */
export function looksOf(block: Block, kinds: ReadonlyMap<string, MarkKind>): (Look | null)[] | null {
    const lines = numbered(block);
    if (lines === null || (block.block !== "diff" && block.block !== "code")) {
        return null;
    }
    const marks = block.marks;
    return [
        null,
        ...lines.map((line) => {
            const covered = covering(marks, line);
            const kind = covered === null ? undefined : kinds.get(covered.mark.kind);
            return {
                change: line.change,
                mark:
                    covered === null
                        ? null
                        : { colour: kind?.colour ?? "warn", says: covered.first ? `${kind?.says ?? covered.mark.kind} ${covered.mark.says}`.trim() : null },
            };
        }),
    ];
}

/** Say whether a line looking so matters, as `]c` goes to it: one a change adds or removes, or a mark covers. */
export function matters(look: Look | null): boolean {
    return look !== null && (look.change !== "same" || look.mark !== null);
}
