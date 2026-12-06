// What a view put in or changed as it answered again, while the operator reads, tinted for a moment and fading, as
// the second lup's page did, so what came is seen to come; a bar at its end instead where the operator asked their
// system for less motion. What the operator types themselves, and a view's first answer, aren't marked.

import { RangeSetBuilder, type Extension } from "@codemirror/state";
import { Decoration, EditorView, ViewPlugin, type DecorationSet, type ViewUpdate } from "@codemirror/view";

import { fromCore, redrawn } from "./annotations";

/** A stretch of the text a view put in or changed, until when it's marked, in milliseconds since the epoch. */
interface Arrival {
    readonly from: number;
    readonly to: number;
    readonly until: number;
}

/** Draws what arrived: each line of it, marked until its moment passes. */
const arriving = ViewPlugin.fromClass(
    class {
        decorations: DecorationSet = Decoration.none;
        #arrivals: Arrival[] = [];
        readonly #view: EditorView;
        #timer: ReturnType<typeof setTimeout> | null = null;

        constructor(view: EditorView) {
            this.#view = view;
        }

        update(update: ViewUpdate): void {
            const now = Date.now();
            this.#arrivals = this.#arrivals
                .filter((each) => each.until > now)
                .map((each) => ({ ...each, from: update.changes.mapPos(each.from, 1), to: update.changes.mapPos(each.to, -1) }))
                .filter((each) => each.to >= each.from);
            const answered = update.docChanged && update.startState.doc.length > 0 && update.transactions.some((each) => each.annotation(fromCore) === true);
            if (answered) {
                update.changes.iterChangedRanges((_fromA, _toA, fromB, toB) => {
                    if (toB > fromB) {
                        this.#arrivals.push({ from: fromB, to: toB, until: now + LASTS });
                    }
                });
                this.#later();
            }
            if (update.docChanged || answered || update.viewportChanged || update.transactions.some((each) => each.effects.some((effect) => effect.is(redrawn)))) {
                this.decorations = this.#drawn(update.view);
            }
        }

        destroy(): void {
            if (this.#timer !== null) {
                clearTimeout(this.#timer);
            }
        }

        /** Draw what's marked again once its moment has passed, so it leaves. */
        #later(): void {
            if (this.#timer !== null) {
                clearTimeout(this.#timer);
            }
            this.#timer = setTimeout(() => {
                this.#timer = null;
                this.#view.dispatch({ effects: redrawn.of(null) });
            }, LASTS + 50);
        }

        #drawn(view: EditorView): DecorationSet {
            const builder = new RangeSetBuilder<Decoration>();
            const lines = new Set<number>();
            for (const each of this.#arrivals) {
                let at = view.state.doc.lineAt(Math.min(each.from, view.state.doc.length));
                const last = view.state.doc.lineAt(Math.min(each.to, view.state.doc.length)).number;
                while (true) {
                    lines.add(at.from);
                    if (at.number >= last) {
                        break;
                    }
                    at = view.state.doc.line(at.number + 1);
                }
            }
            for (const from of [...lines].sort((one, other) => one - other)) {
                builder.add(from, from, mark);
            }
            return builder.finish();
        }
    },
    { decorations: (plugin) => plugin.decorations },
);

/** How long, in milliseconds, what arrived stays marked: its tint's fading. */
const LASTS = 1500;

const mark = Decoration.line({ class: "lup-arrived" });

/** The look of what arrived: tinted in the selection's colour, fading; a bar at the line's end where motion is reduced. */
const look = EditorView.theme({
    ".lup-arrived": { animation: "lup-arrived 1.5s ease-out" },
    "@keyframes lup-arrived": { from: { backgroundColor: "var(--lup-selection)" } },
    "@media (prefers-reduced-motion: reduce)": {
        ".lup-arrived": { animation: "none", boxShadow: "inset -3px 0 0 var(--lup-info)" },
    },
});

/** Mark what a view put in or changed as it answered again, for a moment. */
export function arrived(): Extension {
    return [arriving, look];
}
