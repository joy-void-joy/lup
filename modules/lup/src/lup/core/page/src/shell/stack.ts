// The stack: the summaries of the folds the top of the document's screen is inside, pinned over the text's top,
// outermost first, a row each, drawn as the document draws them, as the second lup's stack had them; a fold leaving
// it as the screen's top leaves the fold, and a click on its row taking the document there. Drawn over the document's
// own editor alone, not the outline's or the window's.

import { type Extension } from "@codemirror/state";
import { EditorView, ViewPlugin, type ViewUpdate } from "@codemirror/view";

import { depthOf, foldKind, nodeAt, offsetOf, type Node } from "../document/tree";
import { redrawn } from "./annotations";
import { shells, type Shell } from "./shell";
import { told } from "./when";

/** How many folds the stack pins at most, the innermost left out past them. */
const ROWS = 6;

/** Return the open folds holding `position` whose summary is on a line before it, outermost first. */
export function holding(root: Node, position: number): Node[] {
    const held: Node[] = [];
    let node: Node | null = nodeAt(root, position);
    while (node !== null) {
        if (foldKind(node) !== null && offsetOf(node) + (node.head[0]?.length ?? 0) < position) {
            held.unshift(node);
        }
        node = node.parent;
    }
    return held;
}

/** Return the row pinning `node`'s summary, as the document draws it: in its kind's colour, each span in its tone, what it says aside after it. */
function row(shell: Shell, node: Node, now: number): HTMLElement {
    const kind = foldKind(node) ?? "";
    const colour = shell.kinds.folds.get(kind)?.colour;
    const standing = node.block?.standing ?? null;
    const drawn = document.createElement("div");
    drawn.className = `lup-stack-row lup-line lup-summary lup-kind-${kind}${standing === null ? "" : ` lup-stands-${standing}`}`;
    drawn.style.cssText = `--lup-depth: ${depthOf(node)};${colour === undefined ? "" : ` --lup-fold: var(--lup-${colour});`}`;
    const spans = node.block?.block === "fold" ? node.block.summary : [{ text: node.head[0] ?? "", tone: "plain", when: null, apart: false, gauge: null, refers: null }];
    for (const span of spans) {
        const said = document.createElement("span");
        const tone = shell.kinds.colour(span.tone);
        const weight = shell.kinds.weight(span.tone);
        said.className = `lup-tone${weight === null ? "" : ` lup-${weight}`}${shell.kinds.slanted(span.tone) ? " lup-slanted" : ""}`;
        if (tone !== null) {
            said.style.color = `var(--lup-${tone})`;
        }
        said.textContent = told(span, now);
        drawn.append(said);
    }
    const aside = (node.block?.aside ?? []).map((span) => told(span, now)).filter((text) => text !== "");
    if (aside.length > 0) {
        const said = document.createElement("span");
        said.className = "lup-aside";
        said.textContent = `  ${aside.join(" · ")}`;
        drawn.append(said);
    }
    drawn.addEventListener("mousedown", (event) => {
        event.preventDefault();
        shell.go(offsetOf(node));
        shell.view.focus();
    });
    return drawn;
}

/** The stack over the document's editor, said again as it scrolls and as what it shows changes. */
const stacking = ViewPlugin.fromClass(
    class {
        readonly #stack: HTMLElement;
        readonly #view: EditorView;
        /** The keys of the folds pinned, outermost first, as last drawn; none to draw them again. */
        #pinned = "";

        constructor(view: EditorView) {
            this.#view = view;
            this.#stack = document.createElement("div");
            this.#stack.className = "lup-stack";
            view.dom.append(this.#stack);
            view.scrollDOM.addEventListener("scroll", this.#scrolled);
            this.#scrolled();
        }

        update(update: ViewUpdate): void {
            if (update.docChanged || update.geometryChanged || update.viewportChanged || update.transactions.some((each) => each.effects.some((effect) => effect.is(redrawn)))) {
                this.#pinned = "";
                this.#scrolled();
            }
        }

        destroy(): void {
            this.#view.scrollDOM.removeEventListener("scroll", this.#scrolled);
            this.#stack.remove();
        }

        /** How tall the stack stands over the text, which scrolling to the cursor keeps clear of. */
        height(): number {
            return this.#stack.offsetHeight;
        }

        readonly #scrolled = (): void => {
            this.#view.requestMeasure({
                read: (view) => {
                    const shell = view.state.facet(shells);
                    if (shell === null || shell.owner !== null) {
                        return null;
                    }
                    // The height in the text the screen starts at; then, row by row, the fold at that depth holding
                    // the line the row stands over, as long as it's held under the folds pinned above it, so the line
                    // under the stack is the one held, and a fold leaves as its last line passes under it.
                    const top = view.scrollDOM.getBoundingClientRect().top - view.documentTop;
                    const held: Node[] = [];
                    while (top > 0 && held.length < ROWS) {
                        const line = view.lineBlockAtHeight(top + held.length * view.defaultLineHeight);
                        const around = holding(shell.document.root, line.from);
                        const next = around[held.length];
                        if (next === undefined || held.some((each, at) => around[at] !== each)) {
                            break;
                        }
                        held.push(next);
                    }
                    return { shell, held, left: view.dom.querySelector<HTMLElement>(".cm-gutters")?.offsetWidth ?? 0 };
                },
                write: (measured) => {
                    if (measured === null) {
                        return;
                    }
                    const pinned = measured.held.map((each) => each.key).join("\n");
                    this.#stack.style.left = `${measured.left}px`;
                    if (pinned === this.#pinned) {
                        return;
                    }
                    this.#pinned = pinned;
                    const now = Date.now();
                    this.#stack.replaceChildren(...measured.held.map((each) => row(measured.shell, each, now)));
                },
            });
        };
    },
);

/** The stack's look: over the text's top, under the window's panels, a rule and a shadow under it. */
const stacked = EditorView.theme({
    ".lup-stack": {
        position: "absolute",
        top: "0",
        right: "0",
        zIndex: "150",
        background: "var(--lup-bg)",
        boxShadow: "0 1px 0 var(--lup-border), 0 4px 6px -2px rgb(0 0 0 / 0.9)",
    },
    ".lup-stack:empty": { display: "none" },
    ".lup-stack-row": {
        whiteSpace: "pre",
        overflow: "hidden",
        textOverflow: "ellipsis",
        height: "var(--lup-lh)",
        lineHeight: "var(--lup-lh)",
        cursor: "pointer",
    },
    ".lup-stack-row:hover": { textDecoration: "underline" },
});

/** The stack, over the document's editor, the cursor kept from under it as the document scrolls to it. */
export function stack(): Extension {
    return [stacking, stacked, EditorView.scrollMargins.of((view) => ({ top: view.plugin(stacking)?.height() ?? 0 }))];
}
