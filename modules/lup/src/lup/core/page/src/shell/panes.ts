// Pane mode: moving between the page's panes, as vim's `Ctrl+W` moves between windows. The panes are where a layout
// puts them (`layout.ts`): columns side by side, each column's panes stacked, a pane's window under it while it's open.
// Space w and h, j, k or l go straight to the pane to that side. Pane mode is entered by Space w w, or by Esc twice in
// Normal mode: an Esc pressed out of insert or visual mode doesn't count, so from insert mode it takes three, and
// pressing Esc to be sure never lands there. In pane mode, h, j, k and l choose the pane to their side, and Enter or
// Esc goes into it; no key reaches a pane until then.

import { getCM } from "@replit/codemirror-vim";

import type { Shell } from "./shell";

/** Say whether `shell`'s vim is in Normal mode, neither inserting nor in visual mode. */
function normal(shell: Shell): boolean {
    const vim = getCM(shell.view)?.state.vim as { insertMode?: boolean; visualMode?: boolean } | null | undefined;
    return vim?.insertMode !== true && vim?.visualMode !== true;
}

/** Return the panes `columns` holds, each as a column and a place in it, each pane's window right under it where it's open, the outline of a pane wherever its layout put it. */
function placed(columns: readonly (readonly Shell[])[]): { readonly shell: Shell; readonly column: number; readonly row: number }[] {
    return columns.flatMap((shells, column) =>
        shells
            .flatMap((shell) => {
                const window = shell.owner === null ? shell.window?.shell() ?? null : null;
                return window === null ? [shell] : [shell, window];
            })
            .map((shell, row) => ({ shell, column, row })),
    );
}

/** The page's panes, keys heard on `page`, which holds them all; `columns` says, as it's asked, which shell draws each pane, column by column, each from the top. */
export class Panes {
    readonly #page: HTMLElement;
    readonly #columns: () => readonly (readonly Shell[])[];
    /** The pane chosen, while in pane mode; none outside it. */
    #chosen: Shell | null = null;
    /** Whether the last key was Esc pressed in Normal mode, which a second makes pane mode. */
    #escaped = false;

    constructor(page: HTMLElement, columns: () => readonly (readonly Shell[])[]) {
        this.#page = page;
        this.#columns = columns;
        page.addEventListener(
            "keydown",
            (event) => {
                this.#heard(event);
            },
            { capture: true },
        );
    }

    /** Return the shell drawing the pane chosen in pane mode; none outside it. */
    chosen(): Shell | null {
        return this.#chosen;
    }

    /** Enter pane mode from the pane `from` draws, else the one the keys are in, else the first, which is chosen. */
    enter(from: Shell | null = null): void {
        this.#chosen = from ?? this.#focused() ?? this.#all()[0]?.shell ?? null;
        this.#escaped = false;
        this.#drawn();
        this.#say("PANES  ·  h, j, k and l choose the pane to that side  ·  Enter or Esc goes into it");
    }

    /** Go from the pane `from` draws to the pane beside it that `key` (h, j, k or l) points at, as Space w and it do. */
    go(from: Shell, key: string): void {
        const next = this.#beside(from, key);
        if (next === null) {
            from.say("no pane there");
            return;
        }
        next.view.focus();
    }

    /** Leave pane mode into the pane chosen. */
    leave(): void {
        const chosen = this.#chosen;
        this.#chosen = null;
        this.#drawn();
        this.#say(null);
        (chosen ?? this.#all()[0]?.shell)?.view.focus();
    }

    /**
     * Return the pane beside `from` that `key` points at: h and l the column to that side, at the same row or its
     * last; j and k the pane under and over it in its column. None where there's none that side.
     */
    #beside(from: Shell, key: string): Shell | null {
        const all = this.#all();
        const here = all.find((each) => each.shell === from);
        if (here === undefined) {
            return null;
        }
        const column = (at: number) => all.filter((each) => each.column === at);
        const at = (row: number, among: typeof all) => among.find((each) => each.row === Math.min(row, (among.at(-1)?.row ?? 0)))?.shell ?? null;
        switch (key) {
            case "h":
                return at(here.row, column(here.column - 1));
            case "l":
                return at(here.row, column(here.column + 1));
            case "j":
                return column(here.column).find((each) => each.row === here.row + 1)?.shell ?? null;
            case "k":
                return column(here.column).find((each) => each.row === here.row - 1)?.shell ?? null;
            default:
                return null;
        }
    }

    /** Hear a key before any pane does: in pane mode, take it; outside, count Esc pressed twice in Normal mode. */
    #heard(event: KeyboardEvent): void {
        if (this.#chosen !== null) {
            event.preventDefault();
            event.stopPropagation();
            if (event.key === "Enter" || event.key === "Escape") {
                this.leave();
                return;
            }
            const next = this.#beside(this.#chosen, event.key);
            if (next !== null) {
                this.#chosen = next;
                this.#drawn();
            }
            return;
        }
        if (event.key !== "Escape" || event.ctrlKey || event.altKey || event.metaKey) {
            this.#escaped = false;
            return;
        }
        const shell = this.#from(event.target);
        const counted = shell !== null && normal(shell);
        if (counted && this.#escaped) {
            event.preventDefault();
            event.stopPropagation();
            this.enter(shell);
            return;
        }
        this.#escaped = counted;
    }

    /** Return every pane where it is. */
    #all(): { readonly shell: Shell; readonly column: number; readonly row: number }[] {
        return placed(this.#columns());
    }

    /** Return the shell drawing the pane the keys are in; none where they're in none. */
    #focused(): Shell | null {
        return this.#from(document.activeElement);
    }

    /** Return the shell drawing the pane `target`, where a key went, is in: the innermost, as a window is inside its pane's editor. */
    #from(target: EventTarget | null): Shell | null {
        if (!(target instanceof Node)) {
            return null;
        }
        const holding = this.#all().filter((each) => each.shell.view.dom.contains(target));
        return holding.find((each) => holding.every((other) => other === each || other.shell.view.dom.contains(each.shell.view.dom)))?.shell ?? null;
    }

    /** Say `text` on the status line of the pane the keys are in, else the first's; none to clear it. */
    #say(text: string | null): void {
        const shell = this.#chosen ?? this.#focused() ?? this.#all()[0]?.shell ?? null;
        (shell?.owner ?? shell)?.say(text);
    }

    /** Mark the page as in pane mode or not, and each pane's frame as chosen or not. */
    #drawn(): void {
        this.#page.classList.toggle("lup-paning", this.#chosen !== null);
        for (const each of this.#all()) {
            each.shell.view.dom.classList.toggle("lup-pane-chosen", this.#chosen === each.shell);
        }
    }
}
