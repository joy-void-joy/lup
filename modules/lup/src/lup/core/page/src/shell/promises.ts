// The shell's promises: what the operator can count on of the document as they move through it, fold it and type,
// while views answer again under them. Each runs on the shell itself, headless, its keys sent as a keyboard sends
// them, with no real time, so how loaded the machine is can't change what happens.

import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { EditorView } from "@codemirror/view";
import fc from "fast-check";
import { expect, test } from "vitest";

import type { Block, Blocks, Diff, Fold, Layout, Line, Markdown, Offer, Viewing } from "../generated/read";
import { every, foldKind, nodeAt, offsetOf, ownLines, section, textOf, type Node } from "../document/tree";
import { blocks, fold } from "../testing/blocks";
import { press, searched } from "../testing/keys";
import { Memory, looks } from "../testing/memory";
import { law, scenario, type Machine } from "../testing/promise";
import { quotedIn } from "./comments";
import { keysHere } from "./frame";
import { framed } from "./frame";
import { defineClipboard } from "./clipboard";
import { bindVim, verbBindings, vimBindings } from "./keymap";
import { hiddenOn } from "./markdown";
import { formulas } from "./maths";
import { colours } from "./palette";
import { beside, cursorFolds, type Beside } from "./margin";
import { Dashboard, Laid, tabsOf, type Tab } from "./layout";
import { Shell, type ShellState, type Tabbing } from "./shell";
import { holding } from "./stack";
import { tokensOf } from "./highlighted";
import { arrived } from "./arrived";
import { fromCore } from "./annotations";
import { passed, said } from "./when";
import times from "../generated/times.json";

bindVim([...vimBindings, ...verbBindings(looks.verbs.map((each) => each.kind))]);

const root: Viewing = { module: "notes", view: "pile", given: { pile: "p" }, filled: [] };

/** What can happen to the shell: the operator's keys, each as vim names it, or a view answering again. */
type Event =
    | { readonly keys: readonly string[] }
    | { readonly answer: Blocks }
    /** The view answering again with what it answered, a block arriving in it at `at`, as an agent's new item does. */
    | { readonly arriving: { readonly at: number; readonly block: Block } };

/** Say whether `event` is a view answering again, rather than the operator's keys. */
function answering(event: Event): boolean {
    return !("keys" in event);
}

/** The fold kinds the shell's runs lay their folds out in: a module's, and one of the core's. */
const kinds = ["note", "body"];

/**
 * What the operator types, each a whole command, as vim names its keys: moving, folding, choosing, entering and leaving
 * insert mode, commenting, sending, and text, which in insert mode each of a command's characters types.
 */
const keys = fc.constantFrom(
    ..."j k l h w b $ 0 gg G za zo zc zr zm zR zM zfn zfb i a A o O x e s S cw cc vls dd >> << ]n [n A*em* A**b** A`c` A-_".split(" ").map((typed) => [...typed]),
    ["<Tab>"],
    ["<S-Tab>"],
    ["<Esc>"],
    ["<C-[>"],
    ["<CR>"],
    ["<BS>"],
    ["<C-CR>"],
    ["u"],
    ["<C-r>"],
    [":w"],
    ...["fn", "fb", "Fn", "Fb", "fz", "c", "x", "d", "t", "h"].map((typed) => ["<Space>", ...typed]),
);

/** The keys that leave insert mode: vim's own, and Ctrl+Enter, which ends the comment being written. */
const leaving = ["<Esc>", "<C-[>", "<C-c>", "<C-CR>"];

function answer(content: Blocks["blocks"]): Blocks {
    return { blocks: content, summary: [], offers: [] };
}

interface Running {
    readonly shell: Shell;
    readonly memory: Memory;
    readonly parent: HTMLElement;
}

/** One fold the document shows: its key, its kind, and the lines its summary and its end are on, from 1. */
interface Spanned {
    readonly key: string;
    readonly kind: string;
    readonly first: number;
    readonly last: number;
}

/** The shell's state, with what its margin shows beside each line, where each fold is, and what's written. */
interface Seen extends ShellState {
    readonly folds: readonly Spanned[];
    /** Beside each line, the first first. */
    readonly margin: readonly Beside[];
    /** The document's text as its tree lays it out. */
    readonly tree: string;
    /** The editor's text with every comment taken out: what the views answered. */
    readonly outside: string;
    /** What the draft holds of each comment, by its node's key. */
    readonly drafted: Readonly<Record<string, string>>;
    /** Each fold the outline shows, as the document's key for it, with the one holding it there and whether it's open. */
    readonly outlined: readonly { readonly key: string; readonly under: string | null; readonly open: boolean }[];
    /** Whether vim's cursor rests on a mark the Markdown hides, where its line shows a character it could rest on instead. */
    readonly onHidden: boolean;
    /** Each node of the document by its key: its text, and whether it shows, under no closed fold. */
    readonly texts: Readonly<Record<string, { readonly text: string; readonly shows: boolean }>>;
    /** Where the cursor is from the start of the innermost node holding it. */
    readonly offset: number;
    /** The keys of the nodes holding the cursor, the innermost first. */
    readonly around: readonly string[];
}

/** Say whether `shell`'s cursor rests on a mark the Markdown hides, where its line shows a character it could rest on instead. */
function restsOnHidden(shell: Shell): boolean {
    const { state } = shell.view;
    const head = state.selection.main.head;
    const line = state.doc.lineAt(head);
    const hidden = hiddenOn(state, head);
    const within = (at: number) => hidden.some((each) => at >= each.from && at < each.to);
    let shows = false;
    for (let at = line.from; at < line.to; at++) {
        shows ||= !within(at);
    }
    return shows && within(head);
}

/** Return what `shell` shows, its margin, its folds and its comments among it, and what `memory`'s draft holds. */
function seen(shell: Shell, memory: Memory): Seen {
    const doc = shell.view.state.doc;
    const bright = cursorFolds(shell, shell.view.state);
    const margin: Beside[] = [];
    for (let number = 1; number <= doc.lines; number++) {
        const line = doc.line(number);
        margin.push(beside(shell, line.from, line.to, bright));
    }
    const folds = every(shell.document.root)
        .filter((node) => foldKind(node) !== null && node.lines > 0)
        .map((node) => {
            const start = offsetOf(node);
            return { key: node.key, kind: foldKind(node) ?? "", first: doc.lineAt(start).number, last: doc.lineAt(start + node.size).number };
        });
    const text = doc.toString();
    const cut = every(shell.document.root)
        .filter((node) => node.kind === "comment")
        .map((node) => ({ from: offsetOf(node) - 1, to: offsetOf(node) + node.size }))
        .sort((one, other) => other.from - one.from);
    const outside = cut.reduce((kept, range) => kept.slice(0, range.from) + kept.slice(range.to), text);
    const drafted = Object.fromEntries(memory.draft.comments.map((comment) => [`comment:${comment.id}`, comment.words]));
    const outline = shell.outline?.shell ?? null;
    const outlined =
        outline === null
            ? []
            : every(outline.document.root).flatMap((node) => {
                  if (node.block?.block !== "fold") {
                      return [];
                  }
                  const holder = node.parent?.block?.block === "fold" ? node.parent.block.id : null;
                  return [{ key: node.block.id, under: holder, open: outline.isOpen(node) }];
              });
    const head = shell.view.state.selection.main.head;
    const shows = (node: Node): boolean => {
        for (let at = node.parent; at !== null; at = at.parent) {
            if (foldKind(at) !== null && !shell.isOpen(at)) {
                return false;
            }
        }
        return true;
    };
    const texts = Object.fromEntries(every(shell.document.root).map((node) => [node.key, { text: textOf(node), shows: shows(node) }]));
    const innermost = nodeAt(shell.document.root, head);
    const offset = head - offsetOf(innermost);
    const around: string[] = [];
    for (let at: Node | null = innermost; at !== null; at = at.parent) {
        around.push(at.key);
    }
    return { ...shell.state(), folds, margin, tree: shell.document.text(), outside, drafted, outlined, onHidden: restsOnHidden(shell), texts, offset, around };
}

const shell: Machine<Running, Seen, Event> = {
    name: "the shell",
    start(by) {
        const memory = new Memory();
        memory.set(root, answer(by.any(blocks(2, kinds))));
        const parent = document.createElement("div");
        const aside = document.createElement("div");
        parent.append(aside);
        document.body.append(parent);
        return { shell: new Shell(parent, root, looks, memory, { aside }), memory, parent };
    },
    events: fc.oneof(
        { weight: 4, arbitrary: keys.map((typed): Event => ({ keys: typed })) },
        { weight: 1, arbitrary: blocks(1, kinds).map((content): Event => ({ answer: answer(content) })) },
        {
            weight: 1,
            arbitrary: fc
                .record({ at: fc.nat({ max: 5 }), made: blocks(1, kinds).filter((made) => made.length > 0) })
                .map(({ at, made }): Event => ({ arriving: { at, block: made[0] as Block } })),
        },
    ),
    async apply(running, event) {
        if ("keys" in event) {
            await press(running.shell, event.keys);
        } else if ("answer" in event) {
            running.memory.set(root, event.answer);
        } else {
            const now = running.memory.answer(root)?.blocks ?? [];
            const block = { ...event.arriving.block, id: `arrived-${now.length}` };
            running.memory.set(root, answer([...now.slice(0, event.arriving.at), block, ...now.slice(event.arriving.at)]));
        }
    },
    state(running) {
        return seen(running.shell, running.memory);
    },
    end(running) {
        running.shell.destroy();
        running.parent.remove();
    },
};

law(shell, "The cursor never leaves insert mode unless the operator leaves it, a view answering again among what can't", (step) => {
    if (step.before.mode !== "insert" || step.after.mode === "insert") {
        return true;
    }
    return "keys" in step.event && step.event.keys.some((key) => leaving.includes(key));
});

law(shell, "A view answering again leaves open what the operator opened and closed what they closed, of the folds it still shows as the same kind", (step) => {
    if (!answering(step.event)) {
        return true;
    }
    const kindBefore = new Map(step.before.folds.map((fold) => [fold.key, fold.kind]));
    const kept = new Set(step.after.closed);
    return step.after.folds.every((fold) => kindBefore.get(fold.key) !== fold.kind || step.before.closed.includes(fold.key) === kept.has(fold.key));
});

/** Return the folds `seen` shows of `kind` under one of the folds keyed in `chosen`, or anywhere where none is. */
function under(seen: Seen, chosen: readonly string[], kind: string): string[] {
    const outer = seen.folds.filter((fold) => chosen.includes(fold.key));
    return seen.folds
        .filter((fold) => fold.kind === kind && (chosen.length === 0 || outer.some((each) => each.first < fold.first && fold.last <= each.last)))
        .map((fold) => fold.key);
}

/** Return the keys typed, where the step is the operator typing them in Normal mode. */
function typedInNormal(step: { readonly before: Seen; readonly event: Event }): readonly string[] | null {
    return "keys" in step.event && step.before.mode === "normal" ? step.event.keys : null;
}

law(shell, "Space F and a fold kind's letter chooses every fold of the kind within what was chosen, or anywhere where nothing was; where there's none, it says so and leaves what was chosen", (step) => {
    const typed = typedInNormal(step);
    if (typed === null || typed.length !== 3 || typed[0] !== "<Space>" || typed[1] !== "F") {
        return true;
    }
    const kind = looks.folds.find((each) => each.kind.letter === typed[2])?.kind.name;
    const found = kind === undefined ? [] : under(step.before, step.before.chosen, kind);
    if (found.length === 0) {
        return step.after.said !== null && JSON.stringify(step.after.chosen) === JSON.stringify(step.before.chosen);
    }
    return JSON.stringify(step.after.chosen) === JSON.stringify(found);
});

law(shell, "Space f and a fold kind's letter chooses the nearest fold of the kind around the cursor alone; where there's none, it says so and leaves what was chosen", (step) => {
    const typed = typedInNormal(step);
    if (typed === null || typed.length !== 3 || typed[0] !== "<Space>" || typed[1] !== "f") {
        return true;
    }
    const kind = looks.folds.find((each) => each.kind.letter === typed[2])?.kind.name;
    const around = step.before.folds.filter((fold) => fold.kind === kind && fold.first <= step.before.line && step.before.line <= fold.last);
    const nearest = around.at(-1);
    if (nearest === undefined) {
        return step.after.said !== null && JSON.stringify(step.after.chosen) === JSON.stringify(step.before.chosen);
    }
    return JSON.stringify(step.after.chosen) === JSON.stringify([nearest.key]);
});

law(shell, "za, zo or zc on what's chosen opens or closes every fold chosen alike, then nothing is chosen", (step) => {
    const typed = typedInNormal(step);
    if (typed === null || typed[0] !== "z" || !["a", "o", "c"].includes(typed[1] ?? "") || typed.length !== 2 || step.before.chosen.length === 0) {
        return true;
    }
    const still = step.before.chosen.filter((key) => step.after.folds.some((fold) => fold.key === key));
    const closed = still.filter((key) => step.after.closed.includes(key));
    const wanted = typed[1] === "o" ? "open" : typed[1] === "c" ? "closed" : step.before.chosen.every((key) => !step.before.closed.includes(key)) ? "closed" : "open";
    return step.after.chosen.length === 0 && closed.length === (wanted === "closed" ? still.length : 0);
});

law(shell, "What's chosen changes only as the operator chooses, acts on it or leaves it with Esc, and a view answering again drops only what it no longer shows", (step) => {
    if (!("keys" in step.event)) {
        const shown = new Set(step.after.folds.map((fold) => fold.key));
        return JSON.stringify(step.after.chosen) === JSON.stringify(step.before.chosen.filter((key) => shown.has(key)));
    }
    const typed = step.event.keys;
    const choosing = step.before.mode === "normal" && (typed[0] === "<Space>" || typed[0] === "<Esc>" || typed[0] === "z");
    return choosing || JSON.stringify(step.after.chosen) === JSON.stringify(step.before.chosen);
});

law(shell, "The editor's text is always the document's, whatever the operator types and however views answer", (step) => step.after.text === step.after.tree);

law(shell, "A view answering again leaves the cursor in what it was in, where that still shows, and on the same character of it, where it reads as it did", (step) => {
    if (!answering(step.event)) {
        return true;
    }
    const was = step.before.at;
    const still = step.after.texts[was];
    if (still === undefined || !still.shows) {
        return true;
    }
    const unchanged = still.text === step.before.texts[was]?.text;
    return step.after.around.includes(was) && (!unchanged || step.after.at !== was || step.after.offset === step.before.offset);
});

law(shell, "The operator's keys change nothing but comments: what the views answered reads the same around them", (step) => answering(step.event) || step.before.outside === step.after.outside);

law(shell, "In Normal mode, vim's cursor never rests on a mark the Markdown hides, where its line shows a character to rest on", (step) => step.after.mode !== "normal" || !step.after.onHidden);

law(shell, "Insert mode is only ever in a comment, one opened where the operator went into it outside one", (step) => step.after.mode !== "insert" || answering(step.event) || step.after.writing !== null);

law(shell, "Out of insert mode, every comment shown says something, and the draft holds what it says", (step) => {
    if (step.after.mode === "insert") {
        return true;
    }
    return Object.entries(step.after.comments).every(([key, text]) => text.trim() !== "" && step.after.drafted[key] === text);
});

law(shell, "A view answering again leaves what each comment it still shows says as it was", (step) => {
    if (!answering(step.event)) {
        return true;
    }
    return Object.entries(step.after.comments).every(([key, text]) => step.before.comments[key] === undefined || step.before.comments[key] === text);
});

scenario("A view answering again keeps what an open fold read under it, the fold naming no module but its view's", async (by) => {
    const reads: Viewing = { module: null, view: "note", given: { number: 1 }, filled: [] };
    const loading: Fold = {
        block: "fold",
        id: "n",
        version: null,
        offers: [],
        reaches: null,
        sighted: null, standing: null,
        aside: [],
        home: null, beside: null,
        kind: "note",
        summary: [{ text: "note", tone: "plain", when: null, apart: false, gauge: null, refers: null }],
        open: true,
        content: reads,
    };
    const memory = single(answer([loading]));
    const under = by.any(blocks(1).filter((made) => made.length > 0));
    memory.set({ ...reads, module: root.module }, answer(under));
    const parent = document.createElement("div");
    const opened = new Shell(parent, root, looks, memory);
    try {
        const read = opened.state().text;
        expect(read.length).toBeGreaterThan("note".length);
        memory.set(root, answer([loading, ...by.any(blocks(1))]));
        expect(opened.state().text.startsWith(read)).toBe(true);
    } finally {
        opened.destroy();
    }
});

law(shell, "The outline holds every fold of an outlined kind the document lays out, under the nearest outlined fold holding it, open as the document has it", (step) => {
    const after = step.after;
    const outlinedKinds = new Set(looks.folds.filter((each) => each.kind.outlined).map((each) => each.kind.name));
    const shown = after.folds.filter((fold) => outlinedKinds.has(fold.kind));
    if (JSON.stringify(after.outlined.map((each) => each.key)) !== JSON.stringify(shown.map((fold) => fold.key))) {
        return false;
    }
    const spans = new Map(shown.map((fold) => [fold.key, fold]));
    return after.outlined.every((each) => {
        const fold = spans.get(each.key);
        const holders = shown.filter((other) => fold !== undefined && other.first < fold.first && fold.last <= other.last);
        const nearest = holders.at(-1)?.key ?? null;
        return each.under === nearest && each.open === !after.closed.includes(each.key);
    });
});

/** Return a shell on `content`, its document's root answered from memory with the review at its top. */
function shellOn(content: Blocks["blocks"]): { shell: Shell; memory: Memory; parent: HTMLElement } {
    const memory = new Memory();
    memory.set(root, answer(content));
    const parent = document.createElement("div");
    const aside = document.createElement("div");
    const main = document.createElement("div");
    parent.append(aside, main);
    document.body.append(parent);
    return { shell: new Shell(main, root, looks, memory, { aside, page: parent }), memory, parent };
}

/** Press `key` as the browser's keyboard does, a key event on `shell`'s editor, which the page's panes hear first. */
function keyed(shell: Shell, key: string): void {
    shell.view.contentDOM.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
}

scenario("Moving in the outline takes the document to that fold, and the document's cursor marks its fold in the outline", async (by) => {
    const content = by.any(blocks(2, kinds).filter((made) => made.some((block) => block.block === "fold" && block.kind === "note")));
    const { shell: opened, parent } = shellOn(content);
    try {
        const outline = opened.outline?.shell ?? null;
        expect(outline).not.toBeNull();
        if (outline === null) {
            return;
        }
        const folds = every(outline.document.root).filter((node) => node.block?.block === "fold");
        expect(folds.length).toBeGreaterThan(0);
        const chosen = folds[by.any(fc.integer({ min: 0, max: Math.max(folds.length - 1, 0) }))];
        if (chosen === undefined || chosen.block === null) {
            return;
        }
        outline.go(offsetOf(chosen));
        opened.outline?.went();
        expect(opened.foldAt()?.key).toBe(chosen.block.id);
        await press(opened, ["G"]);
        const marked = nodeAt(outline.document.root, outline.view.state.selection.main.head);
        // The innermost fold holding the cursor that the outline shows: a note, or a file.
        let around = opened.foldAt();
        while (around !== null && opened.kinds.folds.get(foldKind(around) ?? "")?.outlined !== true) {
            around = around.parent;
        }
        expect(marked.block?.id).toBe(around?.key ?? marked.block?.id);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("Esc twice in Normal mode enters pane mode, an Esc leaving insert mode not counted, and h then Enter goes into the outline", async (by) => {
    const content = by.any(blocks(1, kinds).filter((made) => made.some((block) => block.block === "line")));
    const { shell: opened, parent } = shellOn(content);
    try {
        await press(opened, ["G", "o", "x"]);
        keyed(opened, "Escape");
        keyed(opened, "Escape");
        expect(opened.panes?.chosen()).toBeNull();
        keyed(opened, "Escape");
        expect(opened.panes?.chosen()).toBe(opened);
        keyed(opened, "h");
        expect(opened.panes?.chosen()).toBe(opened.outline?.shell);
        keyed(opened, "Enter");
        expect(opened.panes?.chosen()).toBeNull();
    } finally {
        opened.destroy();
        parent.remove();
    }
});

/** Return the shell drawing `opened`'s window, which a scenario expects open. */
function windowOf(opened: Shell): Shell {
    const inner = opened.window?.shell() ?? null;
    expect(inner).not.toBeNull();
    if (inner === null) {
        throw new Error("the window isn't open");
    }
    return inner;
}

scenario("Ctrl+Enter opens the window on the review of what the draft sends, Esc closes it, and Ctrl+Enter in it sends", async (by) => {
    const content = by.any(blocks(1, kinds).filter((made) => made.some((block) => block.block === "line")));
    const { shell: opened, memory, parent } = shellOn(content);
    try {
        await press(opened, ["G", "o", "h", "i", "<Esc>"]);
        expect(memory.draft.comments.map((each) => each.words)).toEqual(["hi"]);
        const before = opened.view.state.selection.main.head;
        await press(opened, ["<C-CR>"]);
        expect(opened.window?.role()).toBe("review");
        expect(windowOf(opened).state().text).toContain("hi");
        await press(windowOf(opened), ["<Esc>"]);
        expect(opened.window?.role()).toBeNull();
        expect(opened.view.state.selection.main.head).toBe(before);
        await press(opened, ["<C-CR>"]);
        await press(windowOf(opened), ["<C-CR>"]);
        expect(memory.draft.comments).toEqual([]);
        expect(opened.window?.role()).toBeNull();
        expect(opened.state().said).toBe("sent 1");
    } finally {
        opened.destroy();
        parent.remove();
    }
});

/** Put `inner`'s cursor on the line of the review that's the part of the draft of id `id`, under the place keyed `place`. */
function onPart(inner: Shell, place: string, id: string): boolean {
    const part = inner.document.node(`root/${place}/${id}`);
    expect(part).not.toBeNull();
    if (part === null) {
        return false;
    }
    // vim's own motions there need the page laid out, which the harness isn't.
    inner.go(offsetOf(part));
    return true;
}

scenario("Space x on a comment's line in the review keeps it back, so a send leaves it in the draft as it is, and Space d there sends it", async (by) => {
    const content = by.any(blocks(1, kinds).filter((made) => made.some((block) => block.block === "line")));
    const { shell: opened, memory, parent } = shellOn(content);
    try {
        await press(opened, ["G", "o", "k", "e", "e", "p", "<Esc>", "<C-CR>"]);
        const id = memory.draft.comments[0]?.id ?? "";
        if (!onPart(windowOf(opened), "to to what it's on", id)) {
            return;
        }
        await press(windowOf(opened), ["<Space>", "x"]);
        expect(memory.draft.comments.map((each) => each.held)).toEqual([true]);
        await press(windowOf(opened), ["<C-CR>"]);
        expect(memory.draft.comments.map((each) => [each.words, each.held])).toEqual([["keep", true]]);
        await press(opened, ["<C-CR>"]);
        const inner = windowOf(opened);
        const part = inner.document.node(`root/to to what it's on/${id}`);
        expect(part).not.toBeNull();
        if (part === null) {
            return;
        }
        // The review's line for the comment: vim's own motions there need the page laid out, which the harness isn't.
        inner.go(offsetOf(part));
        await press(inner, ["<Space>", "d"]);
        expect(memory.draft.comments.map((each) => each.held)).toEqual([false]);
        await press(windowOf(opened), ["<C-CR>"]);
        expect(memory.draft.comments).toEqual([]);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("Space s on a comment sends it to the party chosen in the window among those the document shows, Enter choosing its line", async (by) => {
    const name = by.any(fc.constantFrom("port-plan", "frictions"));
    const party: Fold = {
        block: "fold",
        id: name,
        version: null,
        offers: [],
        reaches: { party: "pile", repository: "harness", path: name },
        sighted: null, standing: null,
        aside: [],
        home: null, beside: null,
        kind: "party",
        summary: [{ text: name, tone: "strong", when: null, apart: false, gauge: null, refers: null }],
        open: null,
        content: [{ block: "line", id: "said", version: null, offers: [], reaches: null, sighted: null, standing: null, aside: [], home: null, beside: null, spans: [{ text: "said", tone: "plain", when: null, apart: false, gauge: null, refers: null }] }],
    };
    const other: Fold = { ...party, id: "other", reaches: { party: "pile", repository: "harness", path: "other" }, summary: [{ text: "other", tone: "strong", when: null, apart: false, gauge: null, refers: null }] };
    const { shell: opened, memory, parent } = shellOn([other, party]);
    try {
        await press(opened, ["G", "o", "t", "o", "<Esc>", "<Space>", "s"]);
        expect(opened.window?.role()).toBe("pick");
        const inner = windowOf(opened);
        const line = every(inner.document.root).find((node) => node.block?.block === "line" && node.head[0] === name);
        expect(line).not.toBeUndefined();
        if (line === undefined) {
            return;
        }
        // The party's line, as `/` and its name would find it: vim's search needs the page laid out, which the harness isn't.
        inner.go(offsetOf(line));
        await press(inner, ["<CR>"]);
        expect(memory.draft.comments.map((each) => each.to)).toEqual([party.reaches]);
        expect(opened.window?.role()).toBeNull();
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("A span naming a moment says, when it's drawn, the time since it in whole seconds, minutes, hours or days, or its first minute's words where it has them", (by) => {
    const at = Date.parse("2026-12-01T09:00:00Z");
    const seconds = by.any(fc.integer({ min: 0, max: 30 * 86400 }));
    const first = by.any(fc.constantFrom(null, "just in"));
    const [size, unit] = ([[86400, "d"], [3600, "h"], [60, "m"], [1, "s"]] as const).find(([each]) => seconds >= each) ?? [1, "s"];
    const told = said({ at: new Date(at).toISOString(), says: "since", before: "waiting ", after: "", first }, at + seconds * 1000);
    expect(told).toBe(seconds < 60 && first !== null ? first : `waiting ${Math.floor(seconds / size)}${unit}`);
});

test("The page says a time since a moment as Python's text form says it, for each time the core says", () => {
    for (const each of times) {
        expect(passed(each.seconds)).toBe(each.said);
    }
});

scenario("The stack pins, over any line, each fold around it whose summary is on a line before it, outermost first, and no other", (by) => {
    const laid = section("root", root, { blocks: by.any(blocks(3, kinds)), summary: [], offers: [] });
    const text = textOf(laid);
    const position = by.any(fc.integer({ min: 0, max: text.length }));
    const around = every(laid).filter((node) => {
        const start = offsetOf(node);
        return foldKind(node) !== null && start + (node.head[0]?.length ?? 0) < position && position <= start + node.size;
    });
    expect(holding(laid, position).map((node) => node.key)).toEqual(around.sort((one, other) => offsetOf(one) - offsetOf(other) || other.size - one.size).map((node) => node.key));
});

scenario("What a view puts in as it answers again is marked as arrived, a view's first answer and what the operator types aren't", (by) => {
    const first = by.any(fc.constantFrom("one\ntwo", "a"));
    const added = by.any(fc.constantFrom("\nthree", "\nb\nc"));
    const view = new EditorView({ parent: document.createElement("div"), extensions: [arrived()] });
    const arrivedLines = (): number => view.contentDOM.querySelectorAll(".lup-arrived").length;
    view.dispatch({ changes: { from: 0, insert: first }, annotations: fromCore.of(true) });
    expect(arrivedLines()).toBe(0);
    view.dispatch({ changes: { from: view.state.doc.length, insert: "typed" } });
    expect(arrivedLines()).toBe(0);
    view.dispatch({ changes: { from: view.state.doc.length, insert: added }, annotations: fromCore.of(true) });
    expect(arrivedLines()).toBe(added.split("\n").length);
    view.destroy();
});

scenario("A file's line is highlighted by the language its path names, on the side of the change it's on, and a file of no language known is drawn as it is", (by) => {
    const name = by.any(fc.constantFrom("def", "class"));
    const kept = `${name} x():\n    pass\n`;
    const diff: Block = { block: "diff", id: "f", version: null, offers: [], reaches: null, sighted: null, standing: null, aside: [], home: null, beside: null, path: "a.py", before: { kind: "text", text: kept }, after: { kind: "text", text: `${kept}y = "z"\n` }, says: [], marks: [], context: 3, open: null };
    const keyword = tokensOf(diff, "before", 1).find((each) => each.from === 0);
    expect(keyword?.classes).toContain("tok-keyword");
    expect(tokensOf(diff, "after", 3).some((each) => each.classes.includes("tok-string"))).toBe(true);
    expect(tokensOf({ ...diff, path: "a.unknown" }, "after", 1)).toEqual([]);
});

test("Every modal the page draws is the window: no module but its own draws a panel, a dialog or an overlay", () => {
    // The gate runs the promises from the page's directory, its sources under `src`.
    const sources = join(process.cwd(), "src");
    const drawing = /showPanel|showDialog|<dialog|role="dialog"|position: ?"?fixed/;
    const files = readdirSync(sources, { recursive: true, encoding: "utf8" }).filter(
        (file) => /\.tsx?$/.test(file) && !file.startsWith("generated") && !file.endsWith("promises.ts"),
    );
    const drawn = files.filter((file) => drawing.test(readFileSync(join(sources, file), "utf8")));
    expect(drawn).toEqual(["shell/window.ts"]);
});

scenario("Ctrl+K lists every command with its keys in the window, and Enter on one runs it, as zR there opens every fold", async (by) => {
    const content = by.any(blocks(2, kinds).filter((made) => made.some((block) => block.block === "fold")));
    const { shell: opened, parent } = shellOn(content);
    try {
        await press(opened, ["z", "M", "<C-k>"]);
        expect(opened.window?.role()).toBe("pick");
        const inner = windowOf(opened);
        const line = every(inner.document.root).find((node) => node.block?.block === "line" && (node.head[0] ?? "").startsWith("zR "));
        expect(line).not.toBeUndefined();
        if (line === undefined) {
            return;
        }
        inner.go(offsetOf(line));
        await press(inner, ["<CR>"]);
        expect(opened.window?.role()).toBeNull();
        expect(opened.state().closed).toEqual([]);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

/** A source answering `root` with `blocks` alone. */
function single(blocks: Blocks): Memory {
    const memory = new Memory();
    memory.set(root, blocks);
    return memory;
}

scenario("A fold of a kind that starts closed shows its summary alone until it's opened, then shows what's under it", async (by) => {
    const content = by.any(fold("n", 1).filter((made) => Array.isArray(made.content) && made.content.length > 0));
    const parent = document.createElement("div");
    const opened = new Shell(parent, root, looks, single(answer([content])));
    try {
        const key = "root/n";
        const node = opened.document.node(key);
        expect(node === null ? null : foldKind(node)).toBe("note");
        expect(opened.state().closed).toContain(key);
        await press(opened, ["z", "f", "n"]);
        expect(opened.state().closed).not.toContain(key);
        await press(opened, ["z", "f", "n"]);
        expect(opened.state().closed).toContain(key);
    } finally {
        opened.destroy();
    }
});

scenario("za on a selection holding folds one inside another closes each of them, however deep they nest", async (by) => {
    const depth = by.any(fc.integer({ min: 2, max: 5 }));
    let made: Fold = foldOf(`f${depth}`, [lineOf("deepest", "the deepest line")]);
    for (let at = depth - 1; at >= 1; at--) {
        made = foldOf(`f${at}`, [made, lineOf(`after${at}`, "after it")]);
    }
    const { shell: opened, parent } = shellOn([made]);
    try {
        opened.go(0);
        await press(opened, ["V", "G", "z", "a"]);
        expect(opened.state().closed).toEqual(Array.from({ length: depth }, (_, at) => ["root", ...Array.from({ length: at + 1 }, (_, each) => `f${each + 1}`)].join("/")));
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("A fold read as it opens reads its view once opened, and shows its answer under its summary", async (by) => {
    const reads: Viewing = { module: "notes", view: "note", given: { number: 1 }, filled: [] };
    const summary = by.any(fc.string({ maxLength: 8 }));
    const loading: Fold = {
        block: "fold",
        id: "n",
        version: null,
        offers: [],
        reaches: null,
        sighted: null, standing: null,
        aside: [],
        home: null, beside: null,
        kind: "note",
        summary: [{ text: summary, tone: "plain", when: null, apart: false, gauge: null, refers: null }],
        open: null,
        content: reads,
    };
    const memory = single(answer([loading]));
    const under = by.any(blocks(1).filter((made) => made.length > 0));
    memory.set(reads, answer(under));
    const opened = new Shell(document.createElement("div"), root, looks, memory);
    try {
        expect(opened.state().text).toBe(summary);
        await press(opened, ["z", "f", "n"]);
        expect(opened.state().text.startsWith(`${summary}\n`)).toBe(true);
        expect(opened.state().text.length).toBeGreaterThan(summary.length);
    } finally {
        opened.destroy();
    }
});

scenario("A fold reads its view only while it's open and shows: closing it, or a fold over it, stops the reading, and it reads afresh as it shows again", async (by) => {
    const reads: Viewing = { module: "notes", view: "note", given: { number: 1 }, filled: [] };
    const said = by.any(fc.constantFrom("what it reads", "a note"));
    const reading: Fold = { ...foldOf("n", []), content: reads };
    const memory = single(answer([foldOf("outer", [lineOf("first", "first"), reading])]));
    memory.set(reads, answer([lineOf("said", said)]));
    const opened = new Shell(document.createElement("div"), root, looks, memory);
    const at = (key: string): void => {
        opened.go(offsetOf(opened.document.node(key) ?? opened.document.root));
    };
    try {
        expect(memory.watching(reads)).toBe(1);
        at("root/outer/n");
        await press(opened, ["z", "c"]);
        expect(memory.watching(reads)).toBe(0);
        await press(opened, ["z", "o"]);
        expect(memory.watching(reads)).toBe(1);
        expect(opened.state().text).toContain(said);
        at("root/outer");
        await press(opened, ["z", "c"]);
        expect(memory.watching(reads)).toBe(0);
        await press(opened, ["z", "o"]);
        expect(memory.watching(reads)).toBe(1);
        memory.set(root, answer([lineOf("first", "first")]));
        expect(memory.watching(reads)).toBe(0);
    } finally {
        opened.destroy();
    }
});

/** Return a Markdown block saying `text`, keyed `id`. */
function written(id: string, text: string): Markdown {
    return { block: "markdown", id, version: null, offers: [], reaches: null, sighted: null, standing: null, aside: [], home: null, beside: null, text, tone: "plain", anchors: [], refers: [], macros: {} };
}

/** Return where the Markdown hides marks on the line `number` of `shell`'s text, from 1, as stretches from the line's start. */
function hiddenOnLine(shell: Shell, number: number): { from: number; to: number }[] {
    const line = shell.view.state.doc.line(number);
    return hiddenOn(shell.view.state, line.from).map((each) => ({ from: each.from - line.from, to: each.to - line.from }));
}

scenario("A Markdown block shows its constructs, the marks that write them hidden, and its text is what the view answered", async (by) => {
    const word = by.any(fc.constantFrom("a", "bc", "def"));
    const text = `# ${word}\nsome *${word}* and **${word}**, \`${word}\`, [${word}](https://x.y)`;
    const opened = new Shell(document.createElement("div"), root, looks, single(answer([written("m", text)])));
    try {
        expect(opened.state().text).toBe(text);
        expect(hiddenOnLine(opened, 1)).toEqual([{ from: 0, to: 2 }]);
        const second = opened.view.state.doc.line(2).text;
        const hidden = hiddenOnLine(opened, 2).map((each) => second.slice(each.from, each.to));
        expect(hidden).toEqual(["*", "*", "**", "**", "`", "`", "[", "]", "(", "https://x.y", ")"]);
    } finally {
        opened.destroy();
    }
});

scenario("l pressed again and again along a line of Markdown goes past every hidden mark, one character shown at a time, to the line's last", async (by) => {
    const pieces = by.any(fc.array(fc.constantFrom("a", "*b*", "**c**", "`d`", "[e](f)", "~~g~~", " "), { minLength: 1, maxLength: 6 }));
    const text = `x${pieces.join("")}y`;
    const opened = new Shell(document.createElement("div"), root, looks, single(answer([written("m", text)])));
    try {
        const hidden = hiddenOnLine(opened, 1);
        const shown = [...text].flatMap((_, at) => (hidden.some((each) => at >= each.from && at < each.to) ? [] : [at]));
        const visited = [opened.view.state.selection.main.head];
        for (let pressed = 0; pressed < text.length; pressed++) {
            await press(opened, ["l"]);
            const head = opened.view.state.selection.main.head;
            if (head !== visited.at(-1)) {
                visited.push(head);
            }
        }
        expect(visited).toEqual(shown);
    } finally {
        opened.destroy();
    }
});

scenario("In a comment, the line the cursor is on shows its marks to be edited, and the comment's other lines hide theirs", async (by) => {
    const word = by.any(fc.constantFrom("a", "bc"));
    const opened = new Shell(document.createElement("div"), root, looks, single(answer([written("m", "text")])));
    try {
        await press(opened, ["o", ..."*", ...word, "*", "<CR>", "*", ...word, "*"]);
        expect(opened.state().mode).toBe("insert");
        expect(hiddenOnLine(opened, 3)).toEqual([]);
        expect(hiddenOnLine(opened, 2)).toEqual([
            { from: 0, to: 1 },
            { from: word.length + 1, to: word.length + 2 },
        ]);
    } finally {
        opened.destroy();
    }
});

scenario("Enter in a comment opens a line at the indentation of the one it's on, with no bullet; Tab nests it under the item above, Shift+Tab takes it out; an indentation left empty goes as the comment ends", async () => {
    const opened = new Shell(document.createElement("div"), root, looks, single(answer([written("m", "text")])));
    try {
        await press(opened, ["o", ..."- a", "<CR>"]);
        expect(opened.view.state.doc.line(3).text).toBe("");
        await press(opened, [..."- b", "<Tab>"]);
        expect(opened.view.state.doc.line(3).text).toBe("  - b");
        await press(opened, ["<CR>"]);
        expect(opened.view.state.doc.line(4).text).toBe("  ");
        await press(opened, ["<S-Tab>"]);
        expect(opened.view.state.doc.line(4).text).toBe("");
        await press(opened, ["<Tab>"]);
        expect(opened.view.state.doc.line(4).text).toBe("  ");
        await press(opened, ["<Esc>"]);
        expect(opened.state().mode).toBe("normal");
        expect(opened.state().text.split("\n").filter((line) => line.length > 0 && line.trim() === "")).toEqual([]);
    } finally {
        opened.destroy();
    }
});

scenario("A table's rows stay a line each, as the view answered them, its columns lined up by what's drawn beside its cells", async (by) => {
    const wide = by.any(fc.constantFrom("ccc", "dddd"));
    const text = `| a | bb |\n|---|---|\n| ${wide} | e |`;
    const parent = document.createElement("div");
    document.body.append(parent);
    const opened = new Shell(parent, root, looks, single(answer([written("m", text)])));
    try {
        expect(opened.state().text).toBe(text);
        const pads = [...parent.querySelectorAll(".lup-md-pad")].map((each) => each.textContent);
        expect(pads.length).toBeGreaterThan(0);
        const rows = [...parent.querySelectorAll(".cm-line")].map((each) => each.textContent ?? "");
        expect(new Set(rows.map((row) => row.length)).size).toBe(1);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

/** Open a shell on one Markdown block saying `text`, drawing `macros`, in a page the document holds, so what's drawn can be read from it; and return it with that page. */
function drawing(text: string, macros: Record<string, string> = {}): { readonly opened: Shell; readonly parent: HTMLElement } {
    const parent = document.createElement("div");
    document.body.append(parent);
    const opened = new Shell(parent, root, looks, single(answer([{ ...written("m", text), macros }])));
    return { opened, parent };
}

/** Return how many formulas `parent` shows drawn, and how many of them say something KaTeX couldn't read, which it draws in the colour of what's wrong. */
function drawnIn(parent: HTMLElement): { readonly drawn: number; readonly wrong: number } {
    const drawn = [...parent.querySelectorAll(".lup-maths")];
    const wrong = drawn.filter((each) => each.classList.contains("lup-maths-wrong") || each.querySelector(`.katex-error, [style*="${colours.err}"]`) !== null);
    return { drawn: drawn.length, wrong: wrong.length };
}

scenario("Maths is drawn over its LaTeX, which stays the text, and nothing in a formula is read as Markdown", async (by) => {
    const inside = by.any(fc.constantFrom("\\{x\\}", "a_1 * b_2 * c", "\\left[ x \\right]", "x_{*}^{**}"));
    const text = `Let $${inside}$ be, and $$\\sum_i ${inside}$$ too.`;
    const { opened, parent } = drawing(text);
    try {
        expect(opened.state().text).toBe(text);
        expect(formulas(opened.view.state).map((each) => [each.tex, each.display, each.drawn])).toEqual([
            [inside, false, true],
            [`\\sum_i ${inside}`, true, true],
        ]);
        expect(hiddenOnLine(opened, 1)).toEqual([]);
        expect(drawnIn(parent)).toEqual({ drawn: 2, wrong: 0 });
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("A dollar that opens or closes nothing stays text: prices, a dollar before a space, an escaped one", async (by) => {
    const text = by.any(fc.constantFrom("It costs $5 and $10.", "Pay $ 3 or $4.", "From \\$x\\$ on.", "a $b $ c", "$$"));
    const { opened, parent } = drawing(text);
    try {
        expect(formulas(opened.view.state)).toEqual([]);
        expect(drawnIn(parent).drawn).toBe(0);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("The cursor in a formula shows its LaTeX, and the formula is drawn again once the cursor leaves it", async (by) => {
    const before = by.any(fc.constantFrom("a", "ab ", "x y "));
    const text = `${before}$x^2$ end`;
    const { opened, parent } = drawing(text);
    try {
        const start = before.length;
        for (let pressed = 0; pressed < text.length; pressed++) {
            const head = opened.view.state.selection.main.head;
            const inside = head >= start && head < start + "$x^2$".length;
            expect(formulas(opened.view.state).map((each) => each.drawn)).toEqual([!inside]);
            expect(drawnIn(parent).drawn).toBe(inside ? 0 : 1);
            await press(opened, ["l"]);
        }
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("Display maths on lines of its own is one formula, whatever its lines start with, as is a ```math fence", async (by) => {
    const lines = by.any(fc.constantFrom(["\\begin{aligned}", "+ a &= b \\\\", "- c &= d", "\\end{aligned}"], ["- x + y", "1. z"]));
    const tex = lines.join("\n");
    const fence = by.any(fc.constantFrom(["$$", "$$"], ["```math", "```"]));
    const text = `Proof.\n${fence[0]}\n${tex}\n${fence[1]}\nDone.`;
    const { opened, parent } = drawing(text);
    try {
        expect(opened.state().text).toBe(text);
        expect(formulas(opened.view.state).map((each) => [each.tex, each.display, each.drawn])).toEqual([[tex, true, true]]);
        expect(drawnIn(parent)).toEqual({ drawn: 1, wrong: 0 });
        expect(parent.querySelectorAll(".cm-line").length).toBe(3);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("Display maths with a comment written between its lines shows as written while the comment is there", async (by) => {
    const words = by.any(fc.constantFrom("why", "this term?"));
    const { opened, parent } = drawing("Then:\n$$\na = b \\\\\nc = d\n$$\nDone.");
    try {
        expect(formulas(opened.view.state).map((each) => each.drawn)).toEqual([true]);
        await press(opened, [":3", "o", ...words, "<Esc>", "G"]);
        expect(opened.state().text).toBe(`Then:\n$$\na = b \\\\\n${words}\nc = d\n$$\nDone.`);
        expect(formulas(opened.view.state).map((each) => each.drawn)).toEqual([false]);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("Maths is drawn with its block's macros, and so is maths in a comment under the block", async (by) => {
    const name = by.any(fc.constantFrom("\\foo", "\\Rr"));
    const { opened, parent } = drawing(`Take $${name}$.`, { [name]: "\\mathbb{R}" });
    const bare = drawing(`Take $${name}$.`);
    try {
        expect(drawnIn(parent)).toEqual({ drawn: 1, wrong: 0 });
        expect(drawnIn(bare.parent)).toEqual({ drawn: 1, wrong: 1 });
        await press(opened, ["o", ..."in $", ...name, "$", "<Esc>", "gg"]);
        expect(drawnIn(parent)).toEqual({ drawn: 2, wrong: 0 });
    } finally {
        opened.destroy();
        parent.remove();
        bare.opened.destroy();
        bare.parent.remove();
    }
});

scenario("In a comment, every formula on the cursor's line shows as written, and those on its other lines are drawn", async (by) => {
    const tex = by.any(fc.constantFrom("x", "a^2"));
    const { opened, parent } = drawing("text");
    try {
        await press(opened, ["o", ..."$", ...tex, ..."$ and $b$", "<CR>", ..."$c$"]);
        expect(opened.state().mode).toBe("insert");
        expect(formulas(opened.view.state).map((each) => [each.tex, each.drawn])).toEqual([
            [tex, true],
            ["b", true],
            ["c", false],
        ]);
        await press(opened, ["<Esc>", "k"]);
        expect(formulas(opened.view.state).map((each) => [each.tex, each.drawn])).toEqual([
            [tex, false],
            ["b", false],
            ["c", true],
        ]);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

/** What a block offers under each of `verbs`: a command of the root view's module, given the block's id. */
function offersOf(id: string, verbs: readonly string[]): Offer[] {
    return verbs.map((verb) => ({ command: `${verb}-it`, module: null, given: { id }, verb, says: `${verb} ${id}`, draws: null, replied: false }));
}

/** A line saying `text`, of id `id`. */
function lineOf(id: string, text: string): Line {
    return { block: "line", id, version: null, offers: [], reaches: null, sighted: null, standing: null, aside: [], home: null, beside: null, spans: [{ text, tone: "plain", when: null, apart: false, gauge: null, refers: null }] };
}

/** Markdown saying `text`, of id `id`. */
function markdownOf(id: string, text: string): Markdown {
    return { block: "markdown", id, version: null, offers: [], reaches: null, sighted: null, standing: null, aside: [], home: null, beside: null, text, tone: "plain", anchors: [], refers: [], macros: {} };
}

/** An open fold of the kind `note`, of id `id`, holding `content`. */
function foldOf(id: string, content: Block[]): Fold {
    return {
        block: "fold",
        id,
        version: null,
        offers: [],
        reaches: null,
        sighted: null,
        standing: null,
        aside: [],
        home: null, beside: null,
        kind: "note",
        summary: [{ text: `the fold ${id}`, tone: "plain", when: null, apart: false, gauge: null, refers: null }],
        open: true,
        content,
    };
}

/** Return `made` with each block offering what `pick` says for it, folds' given content among them. */
function offering(made: readonly Block[], pick: (id: string) => readonly string[]): Block[] {
    return made.map((block) => {
        const offered = { ...block, offers: offersOf(block.id, pick(block.id)) };
        return offered.block === "fold" && Array.isArray(offered.content) ? { ...offered, content: offering(offered.content, pick) } : offered;
    });
}

scenario("Space d marks done on the innermost block at the cursor that offers it, Space x puts decline in its place there, and the second Ctrl+Enter sends what's marked", async (by) => {
    const item: Line = { ...lineOf("item", "an item"), offers: offersOf("item", ["done"]) };
    const body: Markdown = { block: "markdown", id: "body", version: null, offers: [], reaches: null, sighted: null, standing: null, aside: [], home: null, beside: null, text: by.any(fc.constantFrom("the body", "a\nb")), tone: "plain", anchors: [], refers: [], macros: {} };
    const concern: Fold = { ...foldOf("c", [item, body]), offers: offersOf("c", ["done", "decline"]) };
    const { shell: opened, memory, parent } = shellOn([concern]);
    try {
        const at = (key: string): void => {
            const node = opened.document.node(key);
            expect(node).not.toBeNull();
            opened.go(node === null ? 0 : offsetOf(node));
        };
        at("root/c/item");
        await press(opened, ["<Space>", "d"]);
        expect(memory.draft.marks.map((each) => [each.on.block, each.offer.verb])).toEqual([["item", "done"]]);
        await press(opened, ["<Space>", "d"]);
        expect(memory.draft.marks).toEqual([]);
        at("root/c/body");
        await press(opened, ["<Space>", "d"]);
        expect(memory.draft.marks.map((each) => [each.on.block, each.offer.verb])).toEqual([["c", "done"]]);
        const id = memory.draft.marks[0]?.id;
        await press(opened, ["<Space>", "x"]);
        expect(memory.draft.marks.map((each) => [each.id, each.on.block, each.offer.verb])).toEqual([[id, "c", "decline"]]);
        await press(opened, ["<Space>", "t"]);
        expect(memory.draft.marks.map((each) => each.offer.verb)).toEqual(["decline"]);
        await press(opened, ["<C-CR>"]);
        expect(opened.window?.role()).toBe("review");
        expect(memory.sent).toEqual([]);
        await press(windowOf(opened), ["<C-CR>"]);
        expect(memory.sent.map((each) => [each.on.block, each.offer.command])).toEqual([["c", "decline-it"]]);
        expect(memory.draft.marks).toEqual([]);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("Space x on a mark's line in the review keeps it back from the send, and Space h there sends it the next time", async (by) => {
    const verb = by.any(fc.constantFrom("done", "decline"));
    const item: Line = { ...lineOf("item", "an item"), offers: offersOf("item", [verb]) };
    const { shell: opened, memory, parent } = shellOn([item]);
    try {
        opened.go(offsetOf(opened.document.node("root/item") ?? opened.document.root));
        await press(opened, ["<Space>", verb === "done" ? "d" : "x", "<C-CR>"]);
        const id = memory.draft.marks[0]?.id ?? "";
        if (!onPart(windowOf(opened), "marked", id)) {
            return;
        }
        await press(windowOf(opened), ["<Space>", "x", "<C-CR>"]);
        expect(memory.sent).toEqual([]);
        expect(memory.draft.marks.map((each) => each.held)).toEqual([true]);
        await press(opened, ["<C-CR>"]);
        if (!onPart(windowOf(opened), "marked", id)) {
            return;
        }
        await press(windowOf(opened), ["<Space>", "h", "<C-CR>"]);
        expect(memory.sent.map((each) => each.id)).toEqual([id]);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

/** The shell over blocks each offering some of the core's verbs, which Space and their keys mark. */
const marking: Machine<Running, { readonly marks: readonly { readonly id: string; readonly block: string; readonly verb: string; readonly offered: boolean; readonly shown: boolean }[] }, Event> = {
    name: "the shell, its blocks offering verbs",
    start(by) {
        const memory = new Memory();
        const made = offering(by.any(blocks(2, kinds)), () => by.any(fc.subarray(["done", "decline", "toggle"])));
        memory.set(root, answer(made));
        const parent = document.createElement("div");
        document.body.append(parent);
        return { shell: new Shell(parent, root, looks, memory), memory, parent };
    },
    events: fc
        .constantFrom(
            ..."j k G gg za zR zM zfn V v Vj Vjj vj".split(" ").map((typed) => [...typed]),
            ...["d", "x", "t", "fn", "Fn", "Fb"].map((typed) => ["<Space>", ...typed]),
            ["<Esc>"],
        )
        .map((typed): Event => ({ keys: typed })),
    async apply(running, event) {
        if ("keys" in event) {
            await press(running.shell, event.keys);
        }
    },
    state(running) {
        return {
            marks: running.memory.draft.marks.map((each) => {
                // The block the core acts on at the send: the first of the mark's id in its view's answer.
                const node = quotedIn(running.shell.document.root, each.on);
                let shown = node !== null;
                for (let at = node?.parent ?? null; at !== null; at = at.parent) {
                    shown &&= foldKind(at) === null || running.shell.isOpen(at);
                }
                return {
                    id: `${each.id} ${each.offer.verb}`,
                    block: node?.key ?? "",
                    verb: each.offer.verb,
                    offered: node?.block?.offers.some((offer) => offer.verb === each.offer.verb) === true,
                    shown,
                };
            }),
        };
    },
    end(running) {
        running.shell.destroy();
        running.parent.remove();
    },
};

law(marking, "A verb is only ever marked on a block that offers it, and a block holds one mark at most", (step) =>
    step.after.marks.every((each) => each.offered) && new Set(step.after.marks.map((each) => each.block)).size === step.after.marks.length,
);

law(marking, "A verb's key marks only what shows, never a block a closed fold hides, whether the cursor, a choice or a selection reached it", (step) => {
    const before = new Set(step.before.marks.map((each) => each.id));
    return step.after.marks.every((each) => before.has(each.id) || each.shown);
});

scenario("Space d over a visual selection marks done on each block whose first line it holds that offers it, and leaves visual mode", async (by) => {
    const count = by.any(fc.integer({ min: 2, max: 4 }));
    const lines = Array.from({ length: count }, (_, at) => ({ ...lineOf(`l${at}`, `line ${at}`), offers: offersOf(`l${at}`, at === 1 ? [] : ["done"]) }));
    const { shell: opened, memory, parent } = shellOn(lines);
    try {
        opened.go(0);
        await press(opened, ["V", ...Array.from({ length: count - 1 }, () => "j"), "<Space>", "d"]);
        expect(opened.state().mode).toBe("normal");
        expect(memory.draft.marks.map((each) => each.on.block)).toEqual(lines.filter((_, at) => at !== 1).map((each) => each.id));
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("Space h on a comment or a marked block keeps it back, so a send leaves it in the draft, and Space h again lets it go", async (by) => {
    const marking = by.any(fc.boolean());
    const item: Line = { ...lineOf("item", "an item"), offers: offersOf("item", ["done"]) };
    const { shell: opened, memory, parent } = shellOn([item]);
    try {
        opened.go(0);
        await press(opened, marking ? ["<Space>", "d"] : ["o", "h", "i", "<Esc>"]);
        const parts = (): { id: string; held: boolean }[] => [...memory.draft.comments, ...memory.draft.marks].map((each) => ({ id: each.id, held: each.held }));
        expect(parts().map((each) => each.held)).toEqual([false]);
        await press(opened, ["<Space>", "h"]);
        expect(parts().map((each) => each.held)).toEqual([true]);
        await press(opened, ["<C-CR>"]);
        await press(windowOf(opened), ["<C-CR>"]);
        expect(parts().map((each) => each.held)).toEqual([true]);
        await press(opened, ["<Space>", "h"]);
        expect(parts().map((each) => each.held)).toEqual([false]);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("\\ hides the outline beside the document and shows it again, the keys staying in the document", async (by) => {
    const content = by.any(blocks(1, kinds));
    const { shell: opened, parent } = shellOn(content);
    try {
        expect(opened.outline?.shown()).toBe(true);
        await press(opened, ["\\"]);
        expect(opened.outline?.shown()).toBe(false);
        await press(opened, ["\\"]);
        expect(opened.outline?.shown()).toBe(true);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("u takes back the last change to the marks and Ctrl+R makes it again, while a mark the draft sent since stays sent", async (by) => {
    const verb = by.any(fc.constantFrom("done", "decline"));
    const key = verb === "done" ? "d" : "x";
    const item: Line = { ...lineOf("item", "an item"), offers: offersOf("item", ["done", "decline"]) };
    const { shell: opened, memory, parent } = shellOn([item]);
    try {
        opened.go(0);
        await press(opened, ["<Space>", key]);
        expect(memory.draft.marks.map((each) => each.offer.verb)).toEqual([verb]);
        await press(opened, ["u"]);
        expect(memory.draft.marks).toEqual([]);
        await press(opened, ["<C-r>"]);
        expect(memory.draft.marks.map((each) => each.offer.verb)).toEqual([verb]);
        await press(opened, ["<C-CR>"]);
        await press(windowOf(opened), ["<C-CR>"]);
        expect(memory.sent.map((each) => each.offer.verb)).toEqual([verb]);
        await press(opened, ["u"]);
        expect(memory.draft.marks).toEqual([]);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("]a goes to the next block waiting on the operator, opening the fold over it, and ]] to the next thing offering something, onto a closed fold's line where one hides it", async (by) => {
    const waiting: Line = { ...lineOf("asks", "a question"), standing: "waiting", offers: offersOf("asks", ["done"]) };
    const closed: Fold = { ...foldOf("f", [lineOf("before", "said first"), waiting]), open: false };
    const plain = lineOf("plain", by.any(fc.constantFrom("nothing to do", "plain")));
    const { shell: opened, parent } = shellOn([plain, closed]);
    try {
        opened.go(0);
        await press(opened, ["]", "]"]);
        expect(nodeAt(opened.document.root, opened.view.state.selection.main.head).key).toBe("root/f");
        expect(opened.isOpen(opened.document.node("root/f") ?? opened.document.root)).toBe(false);
        opened.go(0);
        await press(opened, ["]", "a"]);
        expect(nodeAt(opened.document.root, opened.view.state.selection.main.head).key).toBe("root/f/asks");
        expect(opened.isOpen(opened.document.node("root/f") ?? opened.document.root)).toBe(true);
        await press(opened, ["[", "a"]);
        expect(opened.state().said).toContain("no thing waiting on you before");
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("/ finds what a closed fold holds and opens each fold over it, n going on to the next match and opening its own, while the folds a match isn't in stay closed", async (by) => {
    const query = by.any(fc.constantFrom("needle", "need"));
    const first: Fold = { ...foldOf("f", [lineOf("x", "said once: the needle")]), open: false };
    const inner: Fold = { ...foldOf("h", [lineOf("y", "a needle again")]), open: false };
    const second: Fold = { ...foldOf("g", [lineOf("z", "nothing here"), inner]), open: false };
    const { shell: opened, parent } = shellOn([lineOf("top", "the top"), first, second, lineOf("end", "the end")]);
    const at = (): string => nodeAt(opened.document.root, opened.view.state.selection.main.head).key;
    const open = (key: string): boolean => opened.isOpen(opened.document.node(key) ?? opened.document.root);
    try {
        opened.go(0);
        await searched(opened, query);
        expect(at()).toBe("root/f/x");
        expect([open("root/f"), open("root/g"), open("root/g/h")]).toEqual([true, false, false]);
        await press(opened, ["n"]);
        expect(at()).toBe("root/g/h/y");
        expect([open("root/f"), open("root/g"), open("root/g/h")]).toEqual([true, true, true]);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("A fold its view opens stays open as the view answers again without saying so, until the operator closes it or the view says it's closed", async (by) => {
    const words = by.any(fc.constantFrom("asked", "said"));
    const told = (open: boolean | null): Fold => ({ ...foldOf("c", [lineOf("in", words)]), open });
    const { shell: opened, memory, parent } = shellOn([told(true)]);
    const open = (): boolean => opened.isOpen(opened.document.node("root/c") ?? opened.document.root);
    try {
        expect(open()).toBe(true);
        memory.set(root, answer([told(null)]));
        expect(open()).toBe(true);
        memory.set(root, answer([told(false)]));
        expect(open()).toBe(false);
        memory.set(root, answer([told(null)]));
        expect(open()).toBe(false);
        memory.set(root, answer([told(true)]));
        opened.go(0);
        await press(opened, ["z", "c"]);
        memory.set(root, answer([told(null)]));
        expect(open()).toBe(false);
        memory.set(root, answer([told(true)]));
        expect(open()).toBe(false);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("A block offering what being seen does is said seen once it has shown, once, and one a closed fold hides only once it's opened", async (by) => {
    const seeing = (id: string): Offer => ({ command: "see", module: null, given: { id }, verb: "seen", says: "seen", draws: null, replied: false });
    const shown: Line = { ...lineOf("shown", "new to you"), sighted: seeing("shown") };
    const hidden: Line = { ...lineOf("hidden", "new, folded"), sighted: seeing("hidden") };
    const closed: Fold = { ...foldOf("f", [hidden]), open: false };
    const content = [shown, lineOf("plain", by.any(fc.constantFrom("nothing new", "plain"))), closed];
    const memory = new Memory();
    memory.set(root, answer(content));
    const parent = document.createElement("div");
    document.body.append(parent);
    const opened = new Shell(parent, root, looks, memory, { dwell: 0 });
    const settled = (): Promise<void> => new Promise((resolve) => setTimeout(resolve, 5));
    try {
        await settled();
        expect(memory.sighted.map((each) => each.split("\n").at(-1))).toEqual(["shown"]);
        memory.set(root, answer(content));
        await settled();
        expect(memory.sighted).toHaveLength(1);
        opened.go(offsetOf(opened.document.node("root/f") ?? opened.document.root));
        await press(opened, ["z", "o"]);
        await settled();
        expect(memory.sighted.map((each) => each.split("\n").at(-1))).toEqual(["shown", "hidden"]);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("The header says what cites the line the cursor is on, the nearest anchor at it or before it, a comment under a line as the line, and a comment over lines cited apart quotes them all", async (by) => {
    const lines = [...by.any(fc.array(fc.constantFrom("a", "- b", "", "c d"), { minLength: 2, maxLength: 5 })), "the end"];
    const at = by.any(fc.integer({ min: 0, max: lines.length - 1 }));
    const starts = by.any(fc.uniqueArray(fc.integer({ min: 1, max: lines.length - 1 }), { maxLength: 3 }));
    const anchors = [0, ...starts].sort((one, other) => one - other).map((line, place) => ({ line, cited: `@7.${place + 1}` }));
    const item: Markdown = { ...written("item-7-text", lines.join("\n")), anchors, offers: offersOf("item-7-text", ["comment"]) };
    const { shell: opened, memory, parent } = shellOn([item]);
    try {
        const header = document.createElement("div");
        const saidAt = (line: number): string => {
            opened.go(opened.view.state.doc.line(line + 1).from);
            framed(opened, header, null);
            return header.textContent ?? "";
        };
        const cited = anchors.findLast((each) => each.line <= at)?.cited ?? "";
        expect(saidAt(at)).toContain(cited);
        opened.go(0);
        await press(opened, ["V", "G", "c", "w", "h", "y", "<Esc>"]);
        expect(memory.draft.comments.map((each) => each.on.lines)).toEqual([lines]);
        framed(opened, header, null);
        expect(header.textContent).toContain(anchors.at(-1)?.cited);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("A comment typed above another leaves the lower one drawn as it is: its first line says whom it reaches, at each key typed", async (by) => {
    const upper = by.any(fc.constantFrom("a", "first line"));
    const lower = by.any(fc.constantFrom("b", "second line"));
    const block: Markdown = { block: "markdown", id: "text", version: null, offers: [], reaches: null, sighted: null, standing: null, aside: [], home: null, beside: null, anchors: [], refers: [], text: `${upper}\n${lower}`, tone: "plain", macros: {} };
    const { shell: opened, parent } = shellOn([block]);
    const firsts = (): string[] => [...parent.querySelectorAll(".lup-comment-first")].map((line) => line.textContent ?? "");
    try {
        await press(opened, ["G", "o", ..."both", "<Esc>"]);
        expect(firsts()).toEqual(["both"]);
        await press(opened, ["g", "g", "o"]);
        for (const key of "which?") {
            await press(opened, [key]);
            expect(firsts()).toContain("both");
        }
        await press(opened, ["<Esc>"]);
        expect(firsts()).toEqual(["which?", "both"]);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("A verb a module declares with a letter of its own marks, on Space and its letter, what offers it, and the line of keys says so", async (by) => {
    const verb = by.any(fc.constantFrom("release", "retry"));
    const declared = { name: verb, letter: "r", says: `${verb} it` };
    bindVim(verbBindings([declared]));
    const extended = { ...looks, verbs: [...looks.verbs, { module: "notes", kind: declared }] };
    const item: Line = { ...lineOf("item", "an item"), offers: offersOf("item", [verb]) };
    const memory = new Memory();
    memory.set(root, answer([item]));
    const parent = document.createElement("div");
    const keys = document.createElement("div");
    document.body.append(parent, keys);
    const opened = new Shell(parent, root, extended, memory, { keys });
    try {
        opened.go(0);
        opened.reframe();
        expect(keys.textContent).toContain(`${verb} item`);
        await press(opened, ["<Space>", "r"]);
        expect(memory.draft.marks.map((each) => each.offer.verb)).toEqual([verb]);
    } finally {
        opened.destroy();
        parent.remove();
        keys.remove();
    }
});

scenario("Once Space is pressed the line of keys lists each key that may follow and what it does here, and after the command, the keys it listed before", async (by) => {
    const verb = by.any(fc.constantFrom("done", "decline"));
    const item: Line = { ...lineOf("item", "an item"), offers: offersOf("item", [verb]) };
    const { shell: opened, parent } = shellOn([item]);
    try {
        opened.go(0);
        const before = keysHere(opened);
        await press(opened, ["<Space>"]);
        const after = keysHere(opened);
        expect(after).toContainEqual({ keys: verb === "done" ? "d" : "x", does: `${verb} item` });
        expect(after).toContainEqual({ keys: "f", does: "choose one of a kind" });
        expect(after.at(-1)).toEqual({ keys: "Esc", does: "cancel" });
        await press(opened, ["<Esc>"]);
        expect(keysHere(opened)).toEqual(before);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

/** A file's change, of path `path`, from `before` to `after`, closed under its header. */
function diffOf(path: string, before: string, after: string): Diff {
    return {
        block: "diff",
        id: path,
        version: null,
        offers: [],
        reaches: null,
        sighted: null,
        standing: null,
        aside: [],
        home: null, beside: null,
        path,
        before: { kind: "text", text: before },
        after: { kind: "text", text: after },
        says: [],
        marks: [],
        context: 3,
        open: false,
    };
}

scenario("A file's added and removed lines are drawn as such, and ]f and ]c go to the next file and the next change, ]c opening the file", async (by) => {
    const kept = by.any(fc.constantFrom("same", "kept line"));
    const first = diffOf("a.py", `${kept}\nold\n`, `${kept}\nnew\n`);
    const second = diffOf("b.py", "", "added\n");
    const { shell: opened, parent } = shellOn([lineOf("top", "the review"), first, second]);
    try {
        opened.go(0);
        await press(opened, ["]", "f"]);
        expect(nodeAt(opened.document.root, opened.view.state.selection.main.head).key).toBe("root/a.py");
        expect(opened.isOpen(opened.document.node("root/a.py") ?? opened.document.root)).toBe(false);
        await press(opened, ["]", "c"]);
        expect(opened.isOpen(opened.document.node("root/a.py") ?? opened.document.root)).toBe(true);
        const head = opened.view.state.selection.main.head;
        expect(opened.view.state.doc.lineAt(head).text.trim()).toBe("old");
        const drawn = [...parent.querySelectorAll(".lup-removed, .lup-added")].map((line) => `${line.classList.contains("lup-added") ? "+" : "-"}${(line.textContent ?? "").trim()}`);
        expect(drawn).toEqual(["-old", "+new"]);
        await press(opened, ["]", "c"]);
        expect(nodeAt(opened.document.root, opened.view.state.selection.main.head).key).toBe("root/b.py");
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("A change's unchanged lines farther than its context from what changed fold away closed, as unchanged lines; one opened, a comment written under a line in it quotes the file's line, and stays under it as the change moves", async (by) => {
    const changed = by.any(fc.integer({ min: 8, max: 12 }));
    const lines = Array.from({ length: 20 }, (_, at) => `l${at + 1}`);
    const text = (each: readonly string[]): string => each.map((line) => `${line}\n`).join("");
    const file: Diff = { ...diffOf("a.py", text(lines), text(lines.map((line, at) => (at + 1 === changed ? "changed" : line)))), open: true };
    const { shell: opened, memory, parent } = shellOn([file]);
    try {
        const runs = (): Node[] => every(opened.document.root).filter((node) => node.kind === "lines");
        // Three lines either side of the line removed and the one put in its place show; the rest fold.
        expect(runs().map((node) => [node.head[0], node.head.length, opened.isOpen(node)])).toEqual([
            ["l1", changed - 4, false],
            [`l${changed + 4}`, 17 - changed, false],
        ]);
        const first = runs()[0];
        expect(first === undefined ? [] : opened.state().closed).toContain(first?.key);
        opened.go(offsetOf(first ?? opened.document.root));
        await press(opened, ["z", "a"]);
        expect(first === undefined ? false : opened.isOpen(first)).toBe(true);
        const block = opened.document.node("root/a.py") ?? opened.document.root;
        // The file's own lines count its header first, then each of its rows: l3 is its fourth.
        opened.go(ownLines(block)[3]?.from ?? 0);
        await press(opened, ["o", "w", "h", "y", "<Esc>"]);
        expect(memory.draft.comments.map((each) => [each.on.block, each.on.line, each.on.lines])).toEqual([["a.py", 3, ["l3"]]]);
        const under = (): string | undefined => {
            const node = every(opened.document.root).find((each) => each.kind === "comment");
            const start = node === undefined ? 0 : offsetOf(node);
            return opened.view.state.doc.sliceString(0, Math.max(start - 1, 0)).split("\n").at(-1);
        };
        expect(under()).toBe("l3");
        // The change moves next to it: l3 shows among the lines around it, its comment under it.
        memory.set(root, answer([{ ...file, after: { kind: "text", text: text(lines.map((line, at) => (at === 1 ? "moved" : line))) } }]));
        await press(opened, []);
        expect(runs().every((node) => !node.head.includes("l3"))).toBe(true);
        expect(under()).toBe("l3");
        expect(memory.draft.comments.map((each) => each.words)).toEqual(["why"]);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("Ctrl+D and Ctrl+U stop at the edge of an open file: on its last line before going on into the next, then on the next's header; going up, on its header, then on the last line before it", async (by) => {
    const step = by.any(fc.integer({ min: 2, max: 5 }));
    const rows = (name: string): string => Array.from({ length: 12 }, (_, at) => `${name}${at + 1}\n`).join("");
    const { shell: opened, parent } = shellOn([lineOf("top", "the top"), { ...diffOf("a.py", "", rows("a")), open: true }, { ...diffOf("b.py", "", rows("b")), open: true }]);
    try {
        // Line 1 the top, 2 a.py's header, 3 to 14 its rows, 15 b.py's header, 16 to 27 its rows.
        const line = (): number => opened.view.state.doc.lineAt(opened.view.state.selection.main.head).number;
        const paging = async (keys: string): Promise<number> => {
            await press(opened, [...String(step), keys]);
            return line();
        };
        opened.go(opened.view.state.doc.line(3).from);
        // As many presses as reach the end, and a few more: paging never stops short of it for good.
        const down: number[] = [];
        for (let pressed = 0; pressed < 27 && down.at(-1) !== 27; pressed++) {
            down.push(await paging("<C-d>"));
        }
        const across = (from: number, to: number): number[] => Array.from({ length: Math.ceil((to - from) / step) }, (_, at) => Math.min(from + (at + 1) * step, to));
        expect(down).toEqual([...across(3, 14), 15, ...across(15, 27)]);
        const up: number[] = [];
        for (let pressed = 0; pressed < 27 && up.at(-1) !== 1; pressed++) {
            up.push(await paging("<C-u>"));
        }
        // Up to b.py's header, across onto a.py's last line, up to its header, across onto the top.
        expect(up).toEqual([...across(-27, -15).map((each) => -each), 14, ...across(-14, -2).map((each) => -each), 1]);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

/** Views and a draft in memory whose sends run only once the promise lets them: the core taking its time. */
class Slow extends Memory {
    pending: (() => void) | null = null;

    override send(): void {
        this.pending = () => {
            super.send();
        };
    }
}

scenario("The second Ctrl+Enter shows at once each part it sends as sending, before the core has run any, until the send ends", async (by) => {
    const words = by.any(fc.constantFrom("go on", "yes"));
    const item: Line = { ...lineOf("item", "an item"), offers: offersOf("item", ["done"]) };
    const memory = new Slow();
    memory.set(root, answer([item, lineOf("other", "another line")]));
    const parent = document.createElement("div");
    document.body.append(parent);
    const opened = new Shell(parent, root, looks, memory);
    const sending = (): string[] => [...parent.querySelectorAll("[data-to], [data-verb]")].map((line) => `${line.getAttribute("data-to") ?? ""}${line.getAttribute("data-verb") ?? ""}`).filter((said) => said.includes("sending"));
    try {
        opened.go(0);
        await press(opened, ["<Space>", "d", "j", "o", ...words, "<Esc>", "<C-CR>"]);
        expect(sending()).toEqual([]);
        await press(windowOf(opened), ["<C-CR>"]);
        expect(sending()).toHaveLength(2);
        expect(opened.state().said).toBe("sending 2…");
        memory.pending?.();
        expect(sending()).toEqual([]);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

/** The system clipboard as the page's promises stand it in: what's written to it, the last read back. */
const clipped: string[] = [];
defineClipboard({
    clipboard: () => ({
        writeText: async (text: string) => {
            clipped.push(text);
        },
        readText: async () => clipped.at(-1) ?? "",
    }),
    tell: () => {},
});

scenario("\"+yy writes the line to the system clipboard, and \"+p in a comment puts what the clipboard holds", async (by) => {
    const text = by.any(fc.constantFrom("copy me", "a line to keep"));
    const { shell: opened, memory, parent } = shellOn([lineOf("line", text)]);
    try {
        opened.go(0);
        await press(opened, ['"', "+", "y", "y"]);
        expect(clipped.at(-1)?.trim()).toBe(text);
        await press(opened, ["o", "x", "<Esc>", '"', "+", "p"]);
        await new Promise((resolve) => setTimeout(resolve, 0));
        await press(opened, [":w"]);
        expect(memory.draft.comments.map((each) => each.words)).toEqual([`x\n${text}`]);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("gd on what a text cites goes to its block where the document shows it, opening the fold over it, Ctrl+O coming back; on nothing cited, to where the block lives; elsewhere it opens its view in the window", async (by) => {
    const cite = by.any(fc.constantFrom("@12", "@dashboard-usable"));
    const target: Line = { ...lineOf("item-12", "the item cited") };
    const holder: Fold = { ...foldOf("concern-3", [target]), open: false };
    const text: Markdown = {
        ...markdownOf("said", `see ${cite} for it`),
        refers: [
            { said: cite, viewing: { module: "inbox", view: "cited", given: { cite }, filled: [] }, block: "item-12" },
            { said: "@99", viewing: { module: "inbox", view: "cited", given: { cite: "@99" }, filled: [] }, block: "item-99" },
        ],
        home: { said: "", viewing: { module: "inbox", view: "concern_view", given: { number: 3 }, filled: [] }, block: "concern-3" },
    };
    const { shell: opened, memory, parent } = shellOn([text, holder]);
    try {
        const at = (): string => nodeAt(opened.document.root, opened.view.state.selection.main.head).key;
        opened.go(offsetOf(opened.document.node("root/said") ?? opened.document.root) + "see ".length);
        await press(opened, ["g", "d"]);
        expect(at()).toBe("root/concern-3/item-12");
        expect(opened.isOpen(opened.document.node("root/concern-3") ?? opened.document.root)).toBe(true);
        await press(opened, ["<C-o>"]);
        expect(at()).toBe("root/said");
        opened.go(offsetOf(opened.document.node("root/said") ?? opened.document.root));
        await press(opened, ["g", "d"]);
        expect(at()).toBe("root/concern-3");
        memory.set(root, answer([{ ...text, text: "see @99 here" }]));
        opened.go(offsetOf(opened.document.node("root/said") ?? opened.document.root) + "see ".length);
        await press(opened, ["g", "d"]);
        expect(opened.window?.role()).toBe("view");
    } finally {
        opened.destroy();
        parent.remove();
    }
});

scenario("A verb's key marks nothing a closed fold hides, where the cursor rests in it or a choice holds it: what the fold offers, else nothing", async (by) => {
    const offersOnFold = by.any(fc.boolean());
    const reaching = by.any(fc.constantFrom("the cursor", "a choice"));
    const hidden: Fold = { ...foldOf("hidden", [lineOf("inside", "inside")]), offers: offersOf("hidden", ["decline"]) };
    const closed: Fold = { ...foldOf("f", [lineOf("first", "first"), hidden]), open: false, offers: offersOnFold ? offersOf("f", ["decline"]) : [] };
    const { shell: opened, memory, parent } = shellOn([lineOf("top", "the top"), closed]);
    try {
        if (reaching === "the cursor") {
            // Where `G` can leave vim's cursor: on the hidden fold's line itself.
            opened.go(offsetOf(opened.document.node("root/f/hidden") ?? opened.document.root));
            await press(opened, ["<Space>", "x"]);
        } else {
            // Every note, the hidden one among them.
            opened.go(0);
            await press(opened, ["<Space>", "F", "n"]);
            expect(opened.chosen()).toContain("root/f/hidden");
            await press(opened, ["<Space>", "x"]);
        }
        expect(memory.draft.marks.map((each) => each.on.block)).toEqual(offersOnFold ? ["f"] : []);
    } finally {
        opened.destroy();
        parent.remove();
    }
});

/** The view of a run's paper, as a pane following the runs shows it. */
function paperOf(run: number): Viewing {
    return { module: "papers", view: "paper", given: { run }, filled: [] };
}

/** A layout as a project's dashboard declares one: the runs, the paper of the run the cursor is in beside them, and that paper's outline. */
const papers: Layout = {
    name: "papers",
    side: "project",
    columns: [
        { width: 2, characters: null, panes: [{ pane: "viewed", name: "runs", shows: root, height: 1 }] },
        { width: 3, characters: null, panes: [{ pane: "following", name: "paper", follows: "runs", height: 1 }] },
        { width: 1, characters: 30, panes: [{ pane: "outlining", name: "sections", outlines: "paper", height: 1 }] },
    ],
};

/** Return a memory answering the runs `runs`, each a fold whose `beside` is its paper, a line said in it, and each run's paper, a section fold of its own. */
function runsIn(runs: readonly number[]): Memory {
    const memory = new Memory();
    memory.set(
        root,
        answer(runs.map((run) => ({ ...foldOf(`run-${run}`, [lineOf("said", `run ${run} says hello`)]), beside: paperOf(run) }))),
    );
    for (const run of runs) {
        memory.set(paperOf(run), answer([foldOf(`section-${run}`, [written("text", `run ${run}'s paper`)])]));
    }
    return memory;
}

/** Return the layout `papers` drawn over `memory` in a page the document holds. */
function laidOut(memory: Memory, tabs: Tabbing | null = null): { readonly laid: Laid; readonly parent: HTMLElement } {
    const parent = document.createElement("div");
    document.body.append(parent);
    const laid = new Laid(parent, papers, looks, memory, root, { extensions: [], outlining: [], tabs });
    return { laid, parent };
}

scenario("A layout draws each of its panes where it puts them: a view in a pane showing one, beside it the view the cursor's block has beside it, and the outline of the pane outlined", async (by) => {
    const runs = by.any(fc.uniqueArray(fc.integer({ min: 1, max: 9 }), { minLength: 1, maxLength: 4 }));
    const { laid, parent } = laidOut(runsIn(runs));
    try {
        const columns = [...parent.querySelectorAll(".lup-column")].map((column) => [...column.querySelectorAll<HTMLElement>(".lup-pane")].map((pane) => pane.dataset["pane"]));
        expect(columns).toEqual([["runs"], ["paper"], ["sections"]]);
        expect(laid.shellOf("runs")?.state().text).toContain(`run ${runs[0]} says hello`);
        expect(laid.shellOf("paper")?.state().text).toContain(`run ${runs[0]}'s paper`);
        expect(laid.shellOf("paper")?.outline?.shell.state().text).toContain(`the fold section-${runs[0]}`);
        expect(parent.querySelectorAll(".lup-keys")).toHaveLength(1);
    } finally {
        laid.destroy();
        parent.remove();
    }
});

scenario("A pane following another shows what the block holding the cursor there has beside it, the paper of the run the cursor moves into", async (by) => {
    const runs = by.any(fc.uniqueArray(fc.integer({ min: 1, max: 9 }), { minLength: 2, maxLength: 4 }));
    const into = by.any(fc.integer({ min: 0, max: runs.length - 1 }));
    const { laid, parent } = laidOut(runsIn(runs));
    try {
        const shell = laid.shellOf("runs");
        if (shell === null) {
            throw new Error("the runs pane shows no view");
        }
        const run = runs[into] ?? 0;
        const node = shell.document.node(`root/run-${run}/said`);
        if (node === null) {
            throw new Error(`run ${run} has no line said`);
        }
        shell.go(offsetOf(node));
        expect(laid.shellOf("paper")?.state().text).toContain(`run ${run}'s paper`);
        expect(laid.shellOf("paper")?.state().text).not.toContain(`run ${runs[(into + 1) % runs.length] ?? 0}'s paper`);
    } finally {
        laid.destroy();
        parent.remove();
    }
});

scenario("Pane mode moves between a layout's panes where they sit: l from the runs to the paper beside them, then to its outline, h back", async () => {
    const { laid, parent } = laidOut(runsIn([1, 2]));
    try {
        const runs = laid.shellOf("runs");
        const paper = laid.shellOf("paper");
        if (runs === null || paper === null) {
            throw new Error("a pane shows no view");
        }
        keyed(runs, "Escape");
        keyed(runs, "Escape");
        expect(laid.panes.chosen()).toBe(runs);
        keyed(runs, "l");
        expect(laid.panes.chosen()).toBe(paper);
        keyed(runs, "l");
        expect(laid.panes.chosen()).toBe(paper.outline?.shell);
        keyed(runs, "h");
        keyed(runs, "h");
        expect(laid.panes.chosen()).toBe(runs);
        keyed(runs, "Enter");
        expect(laid.panes.chosen()).toBeNull();
    } finally {
        laid.destroy();
        parent.remove();
    }
});

scenario("gt and gT go between the dashboard's tabs, each layout kept as it was, the address following the tab shown", async (by) => {
    const memory = runsIn([1, 2]);
    const parent = document.createElement("div");
    document.body.append(parent);
    const core: Layout = { name: "lup", side: "dev", columns: [{ width: 1, characters: null, panes: [{ pane: "viewed", name: "document", shows: null, height: 1 }] }] };
    const tabs: Tab[] = [
        { repository: null, owned: { module: "core", kind: core }, address: "/" },
        { repository: null, owned: { module: "papers", kind: papers }, address: "/lup-next/papers" },
    ];
    const going = by.any(fc.constantFrom(["g", "t"], ["g", "T"]));
    const dashboard = new Dashboard(parent, tabs, "/", (into, tab, tabbing) => new Laid(into, tab.owned.kind, looks, memory, root, { extensions: [], outlining: [], tabs: tabbing }));
    try {
        const first = dashboard.shown();
        const shell = first?.shells()[0];
        if (first === null || shell === undefined) {
            throw new Error("the first tab shows no layout");
        }
        await press(shell, going);
        expect(dashboard.shown()?.layout.name).toBe("papers");
        expect(location.pathname).toBe("/lup-next/papers");
        expect(first.element.parentElement?.hidden).toBe(true);
        const second = dashboard.shown()?.shells()[0];
        if (second === undefined) {
            throw new Error("the second tab shows no layout");
        }
        await press(second, going);
        expect(dashboard.shown()).toBe(first);
        expect(location.pathname).toBe("/");
    } finally {
        dashboard.destroy();
        parent.remove();
    }
});

scenario("The dashboard's tabs are every project's layouts: the home repository's first, lup's own at /, then each other project's, each at its repository's address", async (by) => {
    const core: Layout = { name: "lup", side: "dev", columns: [{ width: 1, characters: null, panes: [{ pane: "viewed", name: "document", shows: null, height: 1 }] }] };
    const others = by.any(fc.uniqueArray(fc.constantFrom("thesis", "harmon", "notes"), { maxLength: 3 }));
    const tabs = tabsOf(
        { ...looks, layouts: [{ module: "papers", kind: papers }, { module: "core", kind: core }] },
        "lup-next",
        others.map((repository) => ({ repository, layouts: [{ module: "core", kind: core }, { module: "papers", kind: papers }] })),
    );
    expect(tabs.map((each) => [each.repository, each.owned.kind.name, each.address])).toEqual([
        [null, "lup", "/"],
        [null, "papers", "/lup-next/papers"],
        ...others.flatMap((repository) => [
            [repository, "lup", `/${repository}/lup`],
            [repository, "papers", `/${repository}/papers`],
        ]),
    ]);
});
