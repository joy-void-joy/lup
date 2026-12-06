// The page laid out as a layout says (`lup.core.shell.layouts`): columns of panes side by side, each column's panes
// stacked. A pane shows a view, drawn by a shell of its own as lup's document is, with its header of where its cursor
// is, its folds, margin, comments and window; or what the block holding the cursor in another pane shows beside it
// (`Shown.beside`), the innermost that shows something, keeping what it showed where none does; or another pane's
// outline. Pane mode moves between them where they sit (`panes.ts`), and one line of keys under them all says what the
// keys do in the pane they're in. lup's own dashboard is the core's layout, the outline beside the document, so the page
// keeps no layout of its own.
//
// The dashboard's tabs, one for each layout, go between them (`Dashboard`): each layout is drawn the first time it's
// shown and kept, hidden while another shows, so what the operator opened and where their cursor was stays put, and
// the address follows the tab (`/lup-next/papers`), so a tab also opens in a browser's tab of its own.

import type { Extension } from "@codemirror/state";

import type { Elsewhere, Layout, Looks, OwnedLayout, Pane, Viewing } from "../generated/read";
import { every, nodeAt, viewKey, type Node } from "../document/tree";
import { standings } from "./palette";
import { Panes } from "./panes";
import { Shell, type Source, type Tabbing } from "./shell";

/** How a layout's panes are drawn: the editors' look, the outline's, and the dashboard's tabs. */
export interface Drawing {
    /** More of each pane's editor: the page's look, its margin, its folds' placeholders. */
    readonly extensions: readonly Extension[];
    /** More of an outline's editor: how it's drawn, as the second lup's overview rows were. */
    readonly outlining: readonly Extension[];
    /** The dashboard's tabs, which `gt` and `gT` go between; none where it has none. */
    readonly tabs: Tabbing | null;
}

/** Return an element of `tag` and `className`, holding `children`. */
function made(tag: string, className: string, ...children: HTMLElement[]): HTMLElement {
    const element = document.createElement(tag);
    element.className = className;
    element.append(...children);
    return element;
}

/** Return the view `shell`'s cursor has beside it: the `beside` of the innermost block holding the cursor that has one; none where none does. */
export function besideCursor(shell: Shell): Viewing | null {
    for (let node: Node | null = nodeAt(shell.document.root, shell.view.state.selection.main.head); node !== null; node = node.parent) {
        const beside = node.block?.beside ?? null;
        if (beside !== null) {
            return beside;
        }
    }
    return null;
}

/** One pane of a layout drawn: its frame, its header, what it's drawn in, and the shell drawing it once it shows a view. */
interface Drawn {
    readonly pane: Pane;
    readonly frame: HTMLElement;
    readonly header: HTMLElement;
    readonly body: HTMLElement;
    shell: Shell | null;
    /** For a pane following another, the key of the view it shows (`viewKey`); none before it shows one. */
    showing: string | null;
}

/** A layout drawn in a page of its own: its panes, in their columns, and the line of keys under them. */
export class Laid {
    readonly layout: Layout;
    /** What holds the layout: its columns, then its line of keys. */
    readonly element: HTMLElement;
    readonly panes: Panes;
    readonly #looks: Looks;
    readonly #source: Source;
    readonly #drawing: Drawing;
    readonly #keys: HTMLElement;
    /** Each pane drawn, in the layout's order, column by column. */
    readonly #drawn: Drawn[];
    /** The shell the keys were last in, which they go back to as the layout shows again. */
    #last: Shell | null = null;

    /**
     * Draw `layout` in `parent`, its views read from `source` with `looks`' kinds; a pane naming no view shows
     * `root`, the dashboard's document.
     */
    constructor(parent: HTMLElement, layout: Layout, looks: Looks, source: Source, root: Viewing, drawing: Drawing) {
        this.layout = layout;
        this.#looks = looks;
        this.#source = source;
        this.#drawing = drawing;
        this.#keys = made("div", "lup-keys");
        const columns = layout.columns.map((column) => {
            const element = made("div", "lup-column");
            element.style.flex = column.characters === null ? `${column.width} 1 0` : `0 0 ${column.characters}ch`;
            // A width of its own never takes more than a share of the page, as the outline beside a narrow document.
            element.style.maxWidth = column.characters === null ? "" : "40%";
            return { column, element };
        });
        const page = made("div", "lup-page", ...columns.map((each) => each.element));
        this.element = made("div", "lup-laid", page, this.#keys);
        this.#drawn = columns.flatMap(({ column, element }) =>
            column.panes.map((pane) => {
                const outlining = pane.pane === "outlining";
                const header = made("div", outlining ? "lup-pane-title" : "lup-where");
                if (outlining) {
                    header.textContent = "outline";
                }
                const body = made("div", outlining ? "lup-outline" : "lup-main");
                const frame = made("div", `lup-pane lup-pane-${pane.pane}`, header, body);
                frame.dataset["pane"] = pane.name;
                frame.style.flex = `${pane.height} 1 0`;
                element.append(frame);
                return { pane, frame, header, body, shell: null, showing: null };
            }),
        );
        this.panes = new Panes(page, () => columns.map(({ element }) => this.#drawn.filter((each) => element.contains(each.frame)).flatMap((each) => this.#shellsOf(each))));
        parent.append(this.element);
        for (const each of this.#drawn) {
            if (each.pane.pane === "viewed") {
                each.shell = this.#shell(each, each.pane.shows ?? root);
            } else if (each.pane.pane === "following") {
                each.body.append(made("div", "lup-following-none"));
                each.body.firstElementChild?.append("nothing beside the cursor yet");
            }
        }
        for (const each of this.#drawn) {
            if (each.shell !== null) {
                this.#moved(each.shell);
            }
        }
    }

    /** Return the shells drawing the layout's panes that show a view, in its order. */
    shells(): Shell[] {
        return this.#drawn.flatMap((each) => (each.shell === null ? [] : [each.shell]));
    }

    /** Return the shell drawing the pane named `name`; none where it shows no view yet, or the layout has no such pane. */
    shellOf(name: string): Shell | null {
        return this.#drawn.find((each) => each.pane.name === name)?.shell ?? null;
    }

    /** Put the keys in the pane they were last in, else the layout's first showing a view. */
    focus(): void {
        (this.#last ?? this.shells()[0])?.view.focus();
    }

    /** Stop reading every view, and leave the page. */
    destroy(): void {
        for (const each of this.#drawn) {
            each.shell?.destroy();
        }
        this.element.remove();
    }

    /** Return the shells drawing `drawn`'s pane: its own, or the outline it draws of another pane. */
    #shellsOf(drawn: Drawn): Shell[] {
        if (drawn.pane.pane !== "outlining") {
            return drawn.shell === null ? [] : [drawn.shell];
        }
        const outlines = drawn.pane.outlines;
        const outlined = this.#drawn.find((each) => each.pane.name === outlines)?.shell?.outline?.shell ?? null;
        return outlined === null ? [] : [outlined];
    }

    /** Return a shell drawing `viewing` in `drawn`'s pane, its outline in the pane outlining it, where one does. */
    #shell(drawn: Drawn, viewing: Viewing): Shell {
        const outline = this.#drawn.find((each) => each.pane.pane === "outlining" && each.pane.outlines === drawn.pane.name);
        return new Shell(drawn.body, viewing, this.#looks, this.#source, {
            extensions: this.#drawing.extensions,
            outlining: this.#drawing.outlining,
            aside: outline?.body ?? null,
            panes: this.panes,
            header: drawn.header,
            keys: this.#keys,
            sharesKeys: true,
            tabs: this.#drawing.tabs,
            moved: (shell) => {
                this.#moved(shell);
            },
        });
    }

    /** Show, in each pane following the one `shell` draws, what its cursor has beside it, where that's another view than it shows. */
    #moved(shell: Shell): void {
        if (shell.view.hasFocus) {
            this.#last = shell;
        }
        const from = this.#drawn.find((each) => each.shell === shell);
        if (from === undefined) {
            return;
        }
        const beside = besideCursor(shell);
        if (beside === null) {
            return;
        }
        for (const each of this.#drawn) {
            if (each.pane.pane !== "following" || each.pane.follows !== from.pane.name || each.showing === viewKey(beside)) {
                continue;
            }
            const focused = each.shell?.view.hasFocus === true;
            each.shell?.destroy();
            each.body.replaceChildren();
            each.showing = viewKey(beside);
            each.shell = this.#shell(each, beside);
            if (focused) {
                each.shell.view.focus();
            }
            this.#moved(each.shell);
        }
    }
}

/** A layout a project's modules declare, where the dashboard shows it: its project, its module, and its address. */
export interface Tab {
    /** The project whose layout it is, by its repository's name; none for the dashboard's home repository's. */
    readonly repository: string | null;
    readonly owned: OwnedLayout;
    /** Its address on the dashboard: `/` for lup's own, else after its repository's name (`/lup-next/papers`). */
    readonly address: string;
}

/**
 * Return the tabs of the home repository's layouts, `looks`', lup's own first, at `/`, then its dev side's and its
 * project side's, each other at its address after `repository`'s name; then those of each project `elsewhere`, in the
 * same order, each at its address.
 */
export function tabsOf(looks: Looks, repository: string | null, elsewhere: readonly Elsewhere[] = []): Tab[] {
    // lup's own first, then the dev side's, then the project side's, each in the order declared.
    const ordered = (layouts: readonly OwnedLayout[]) => [
        ...layouts.filter((each) => each.module === "core"),
        ...layouts.filter((each) => each.module !== "core" && each.kind.side === "dev"),
        ...layouts.filter((each) => each.module !== "core" && each.kind.side === "project"),
    ];
    const at = (project: string, owned: OwnedLayout) => `/${encodeURIComponent(project)}/${encodeURIComponent(owned.kind.name)}`;
    return [
        ...ordered(looks.layouts).map((owned, index) => ({ repository: null, owned, address: index === 0 || repository === null ? "/" : at(repository, owned) })),
        ...elsewhere.flatMap((project) => ordered(project.layouts).map((owned) => ({ repository: project.repository, owned, address: at(project.repository, owned) }))),
    ];
}

/** Makes the layout of a tab, in `parent`, `tabs` its dashboard's: at once, or once its project's socket says its kinds. */
export type Making = (parent: HTMLElement, tab: Tab, tabs: Tabbing) => Laid | Promise<Laid>;

/** A tab's body: what holds its layout, and the layout once it's drawn. */
interface Body {
    readonly element: HTMLElement;
    laid: Laid | null;
}

/** How often, in milliseconds, the top line counts again what waits and what's new. */
const COUNTED = 2_000;

/** The dashboard: a line along its top, as the second lup's bar was, saying it's lup's, one tab for each layout of each project it serves, whether the page is live, and how much of what the tab shown holds waits on the operator and is new to them; and the layout of the tab shown under it. */
export class Dashboard implements Tabbing {
    readonly element: HTMLElement;
    readonly #tabs: readonly Tab[];
    readonly #line: HTMLElement;
    readonly #tally: HTMLElement;
    readonly #live: HTMLElement;
    readonly #bodies = new Map<string, Body>();
    readonly #make: Making;
    readonly #counting: ReturnType<typeof setInterval>;
    #shown = 0;

    /** Draw `tabs` in `parent`, showing the one at `address`, else the first, each layout drawn as `make` draws it the first time it shows. */
    constructor(parent: HTMLElement, tabs: readonly Tab[], address: string, make: Making) {
        this.#tabs = tabs;
        this.#make = make;
        this.#line = made("div", "lup-tabs-line");
        this.#tally = made("span", "lup-tally");
        this.#live = made("span", "lup-live");
        const brand = made("span", "lup-brand");
        brand.textContent = "lup";
        this.element = made("div", "lup-dashboard", made("div", "lup-tabs", brand, this.#line, this.#tally, this.#live));
        parent.append(this.element);
        this.connected(true);
        this.show(Math.max(0, tabs.findIndex((each) => each.address === address)));
        // How much waits and is new is counted again every so often, from what the tab shown's documents hold.
        this.#counting = setInterval(() => {
            this.#counted();
        }, COUNTED);
        this.#counted();
    }

    /** Say on the top line whether the page is live: its socket to lup open, or lost. */
    connected(live: boolean): void {
        this.#live.textContent = live ? "live" : "not live";
        this.#live.classList.toggle("lup-live-lost", !live);
    }

    /** Count what the tab shown's documents hold that waits on the operator, and what's new to them, each block once, and say it on the top line. */
    #counted(): void {
        const stands = new Map<string, string>();
        for (const shell of this.shown()?.shells() ?? []) {
            if (shell.owner !== null) {
                continue;
            }
            for (const node of every(shell.document.root)) {
                const standing = node.block?.standing ?? null;
                if (node.block !== null && standing !== null) {
                    stands.set(node.block.id, standing);
                }
            }
        }
        const waiting = [...stands.values()].filter((each) => each === "waiting").length;
        const fresh = [...stands.values()].filter((each) => each === "new").length;
        const said = [
            ...(waiting > 0 ? [`${standings.waiting} ${waiting} waiting on you`] : []),
            ...(fresh > 0 ? [`${standings.new} ${fresh} new`] : []),
        ].join(" · ");
        if (this.#tally.textContent !== said) {
            this.#tally.textContent = said;
        }
    }

    /** Return the layout drawn under the tab shown; none where there's no tab, or it isn't drawn yet. */
    shown(): Laid | null {
        const tab = this.#tabs[this.#shown];
        return tab === undefined ? null : (this.#bodies.get(tab.address)?.laid ?? null);
    }

    /** Return every layout drawn so far, shown or not. */
    drawn(): Laid[] {
        return [...this.#bodies.values()].flatMap((body) => (body.laid === null ? [] : [body.laid]));
    }

    next(): void {
        this.show((this.#shown + 1) % Math.max(1, this.#tabs.length));
    }

    previous(): void {
        this.show((this.#shown - 1 + this.#tabs.length) % Math.max(1, this.#tabs.length));
    }

    /** Show the tab at `at`, its layout drawn the first time, every other hidden, the address following it. */
    show(at: number): void {
        const tab = this.#tabs[at];
        if (tab === undefined) {
            return;
        }
        this.#shown = at;
        for (const body of this.#bodies.values()) {
            body.element.hidden = true;
        }
        let body = this.#bodies.get(tab.address);
        if (body === undefined) {
            const element = made("div", "lup-tab-body");
            this.element.append(element);
            const drawing: Body = { element, laid: null };
            body = drawing;
            this.#bodies.set(tab.address, drawing);
            const making = this.#make(element, tab, this);
            if (making instanceof Laid) {
                drawing.laid = making;
            } else {
                element.append(made("div", "lup-following-none"));
                element.firstElementChild?.append(`opening ${tab.repository ?? "the project"}…`);
                void making.then((laid) => {
                    element.firstElementChild?.remove();
                    drawing.laid = laid;
                    if (this.#tabs[this.#shown] === tab) {
                        laid.focus();
                    }
                });
            }
        }
        body.element.hidden = false;
        this.#line.replaceChildren(
            ...this.#tabs.map((each, index) => {
                const item = made("a", `lup-tab lup-tab-${each.owned.kind.side}${index === at ? " lup-tab-shown" : ""}`);
                item.textContent = each.repository === null ? each.owned.kind.name : `${each.repository} · ${each.owned.kind.name}`;
                item.setAttribute("href", each.address);
                item.addEventListener("click", (event) => {
                    event.preventDefault();
                    this.show(index);
                });
                return item;
            }),
        );
        if (location.pathname !== tab.address) {
            history.pushState(null, "", tab.address);
        }
        body.laid?.focus();
    }

    /** Stop reading every view, and leave the page. */
    destroy(): void {
        clearInterval(this.#counting);
        for (const laid of this.drawn()) {
            laid.destroy();
        }
        this.element.remove();
    }
}
