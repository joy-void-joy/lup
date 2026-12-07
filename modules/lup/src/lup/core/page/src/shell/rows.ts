// How each line of a file a block shows (a `Diff`'s change, a `Code`'s text) is drawn: a line a change adds tinted and
// barred in one colour, a line it removes in another, and a stretch a mark covers barred and tinted in its kind's
// colour, what it says at its first line's end (`Mark`, `MarkKind`).

import type { Block, MarkKind } from "../generated/read";
import { covering, linesOf, rowsOf, type Row } from "../document/tree";

/** How one line of a file shows: how the change takes it, its number on the side it's on, and the mark covering it, where one does. */
export interface Look {
    readonly change: Row["change"];
    /** Its number, from 1, in the file as the change leaves it, or as it was for a line the change removes. */
    readonly number: number;
    /** The mark covering it, its kind's colour, and, on its first line, what it says; none where none covers it. */
    readonly mark: { readonly colour: string; readonly says: string | null } | null;
}

/** Return a file block's lines, numbered from 1 on each side they're on: a change's rows, or a file's lines as they stand; none for any other block. */
function numbered(block: Block): readonly Row[] | null {
    switch (block.block) {
        case "diff":
            return rowsOf(block);
        case "code":
            return linesOf(block.text).map((text, at) => ({ change: "same", text, before: at + 1, after: at + 1 }));
        default:
            return null;
    }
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
                number: line.after ?? line.before ?? 0,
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
