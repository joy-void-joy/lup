// The keymaps' engines, and the shell's named commands they reach.
//
// A keymap is a module's data: the engine it runs, and its bindings from keys to the shell's commands. The engines
// are the page's own: vim's is CodeMirror's vim mode, the shell's commands threaded into it as its actions, a key's
// `{kind}` the fold kind's letter typed after it. A command is named once here and does the same wherever a binding
// reaches it.

import { foldedRanges } from "@codemirror/language";
import { Vim, getCM } from "@replit/codemirror-vim";

import type { FoldKind, Referred, Verb } from "../generated/read";
import { counted, every, foldKind, nodeAt, offsetOf, ownLines, type Node } from "../document/tree";
import { bindIndenting } from "./markdown";
import { looksOf, matters } from "./rows";
import { shells, type Shell } from "./shell";

/** A mode a binding works in. */
export type Mode = "normal" | "visual" | "insert";

/** A key, or a sequence of them as vim writes them, bound to one of the shell's commands. */
export interface Bind {
    readonly keys: string;
    readonly command: string;
    readonly modes: readonly Mode[];
}

/** What a command is given: the fold kind typed after its key, where its key takes one. */
interface Given {
    readonly kind: string | null;
}

/** Return the fold kind typed after a command's key; none, said on the status line, where no kind takes that letter. */
function typed(shell: Shell, given: Given): FoldKind | null {
    const kind = given.kind === null ? null : shell.kinds.byLetter(given.kind);
    if (kind === null) {
        shell.say(`no kind of fold is \`${given.kind ?? ""}\``);
    }
    return kind;
}

/**
 * Return the keys of what an action acts on: every fold vim's visual mode selects the summary line of, leaving visual
 * mode; else every fold chosen; else the innermost fold the cursor is in.
 */
function reached(shell: Shell): readonly string[] {
    const selected = shell.visual();
    if (selected !== null) {
        shell.unselect();
        return shell
            .blocksIn(selected)
            .filter((node) => foldKind(node) !== null)
            .map((node) => node.key);
    }
    const chosen = shell.chosen();
    if (chosen.length > 0) {
        return chosen;
    }
    const node = shell.foldAt();
    return node === null ? [] : [node.key];
}

/** Choose every fold of `kind` vim's visual mode selects the summary line of, leaving visual mode; say how many, or that there's none. */
function chooseSelected(shell: Shell, kind: FoldKind, selected: { from: number; to: number }): void {
    shell.unselect();
    const found = shell
        .blocksIn(selected)
        .filter((node) => foldKind(node) === kind.name)
        .map((node) => node.key);
    if (found.length === 0) {
        shell.say(`no ${kind.called} selected`);
        return;
    }
    shell.choose(found);
    shell.say(`${kind.called}: ${found.length} chosen`);
}

/**
 * Open or close every fold `keys` names, or toggle them together where `open` is none: open them all unless all are
 * open. Where they were chosen, nothing is chosen after, and the status line says what was done.
 */
function folded(shell: Shell, keys: readonly string[], open?: boolean): void {
    const nodes = keys.flatMap((key) => {
        const node = shell.document.node(key);
        return node === null ? [] : [node];
    });
    const opening = open ?? !nodes.every((node) => shell.isOpen(node));
    shell.fold(nodes.map((node) => node.key), opening);
    if (shell.chosen().length > 0) {
        shell.choose([]);
        shell.say(`${counted(nodes.length, "fold")} ${opening ? "opened" : "closed"}`);
    }
}

/** Choose the nearest fold of `kind` around the cursor; where there's none, say so and leave what's chosen. */
function nearest(shell: Shell, kind: FoldKind): boolean {
    const node = shell.foldAt(kind.name);
    if (node === null) {
        shell.say(`no ${kind.called} around the cursor`);
        return false;
    }
    shell.choose([node.key]);
    shell.say(null);
    return true;
}

/** One of the shell's commands: what it does, as the palette of commands says it, and what runs it. */
export interface Command {
    readonly says: string;
    /** What it does in a few words, as the line of keys lists it after a key leading it, as Space; none says it whole. */
    readonly short?: string;
    readonly run: (shell: Shell, given: Given) => void;
}

/** The shell's named commands, each doing the same wherever a binding reaches it. */
export const commands: Readonly<Record<string, Command>> = {
    /** Open or close what's chosen, or the innermost fold the cursor is in, as `za` does. */
    "fold-toggle": {
        says: "open or close the fold the cursor is in, or every fold chosen or selected",
        short: "open or close",
        run: (shell) => {
            folded(shell, reached(shell));
        },
    },
    /** Open what's chosen, or the innermost fold the cursor is in. */
    "fold-open": {
        says: "open the fold the cursor is in, or every fold chosen or selected",
        short: "open",
        run: (shell) => {
            folded(shell, reached(shell), true);
        },
    },
    /** Close what's chosen, or the innermost fold the cursor is in. */
    "fold-close": {
        says: "close the fold the cursor is in, or every fold chosen or selected",
        short: "close",
        run: (shell) => {
            folded(shell, reached(shell), false);
        },
    },
    /** Choose the nearest fold of the kind typed after the key, then open or close it: `zf` and its letter. */
    "fold-nearest": {
        says: "open or close the nearest fold of a kind",
        short: "open or close one of a kind",
        run: (shell, given) => {
            const kind = typed(shell, given);
            if (kind !== null && nearest(shell, kind)) {
                folded(shell, shell.chosen());
                shell.say(null);
            }
        },
    },
    /** Choose the nearest fold of the kind typed after the key around the cursor, in place of what was chosen. */
    "choose-nearest": {
        says: "choose the nearest fold of a kind; in visual mode, every one selected",
        short: "choose one of a kind",
        run: (shell, given) => {
            const kind = typed(shell, given);
            const selected = shell.visual();
            if (kind !== null && selected !== null) {
                chooseSelected(shell, kind, selected);
            } else if (kind !== null) {
                nearest(shell, kind);
            }
        },
    },
    /**
     * Choose every fold of the kind typed after the key within what's chosen, or everywhere where nothing is; where
     * there's none, say so and leave what's chosen.
     */
    "choose-every": {
        says: "choose every fold of a kind within what's chosen, or everywhere; in visual mode, every one selected",
        short: "choose every one of a kind",
        run: (shell, given) => {
            const kind = typed(shell, given);
            if (kind === null) {
                return;
            }
            const selected = shell.visual();
            if (selected !== null) {
                chooseSelected(shell, kind, selected);
                return;
            }
            const chosen = shell.chosen();
            const under =
                chosen.length === 0
                    ? every(shell.document.root)
                    : chosen.flatMap((key) => {
                          const node = shell.document.node(key);
                          return node === null ? [] : every(node).slice(1);
                      });
            const found = under.filter((node) => foldKind(node) === kind.name).map((node) => node.key);
            if (found.length === 0) {
                shell.say(`no ${kind.called} ${chosen.length === 0 ? "anywhere" : "in what's chosen"}`);
                return;
            }
            shell.choose(found);
            shell.say(`${kind.called}: ${new Set(found).size} chosen`);
        },
    },
    /** Choose nothing and clear what the status line says; in the window, close it: Esc. */
    "choose-none": {
        says: "choose nothing; in the window, close it",
        run: (shell) => {
            if (shell.owner !== null) {
                if (shell.owner.window?.shell() === shell) {
                    shell.owner.window.close();
                }
                return;
            }
            shell.choose([]);
            shell.say(null);
        },
    },
    /**
     * End the comment being written, as leaving insert mode does; outside one, open the window on the review of what
     * the draft sends where; in the review, send the draft: Ctrl+Enter.
     */
    "send": {
        says: "end the comment written; open the review; in the review, send the draft",
        run: (shell) => {
            const cm = getCM(shell.view);
            if (shell.comments.writing() !== null && cm !== null) {
                Vim.handleKey(cm, "<Esc>", "mapping");
                return;
            }
            if (shell.owner !== null) {
                shell.owner.window?.close();
                shell.owner.comments.send();
                return;
            }
            shell.comments.flush();
            if (shell.review().blocks.length === 0) {
                shell.say("the draft holds nothing to send");
                return;
            }
            shell.window?.review(shell.review());
        },
    },
    /** Keep the comment or the mark at the cursor back from sends, or let it go: Space h, there or on its line in the review. */
    "hold": {
        says: "keep a comment or a mark back from sends, or let it go",
        short: "keep back",
        run: (shell) => {
            held(shell);
        },
    },
    /** In a picker, choose the line the cursor is on; elsewhere go down a line to its first character, as vim's Enter does. */
    "enter": {
        says: "in a picker, choose the line; elsewhere go down a line",
        run: (shell) => {
            if (shell.owner?.window?.choose(shell.lineId()) === true) {
                return;
            }
            if (shell.owner !== null && shell.owner.outline?.shell === shell) {
                shell.owner.view.focus();
                return;
            }
            const cm = getCM(shell.view);
            if (cm !== null) {
                Vim.handleKey(cm, "+", "mapping");
            }
        },
    },
    /** Enter pane mode, to move between the page's panes: Space w w, or Esc twice. */
    "panes": {
        says: "move between the page's panes, in pane mode",
        short: "pane mode",
        run: (shell) => {
            (shell.owner ?? shell).panes?.enter(shell);
        },
    },
    "pane-left": {
        says: "go to the pane on the left",
        short: "pane left",
        run: (shell) => {
            (shell.owner ?? shell).panes?.go(shell, "h");
        },
    },
    "pane-down": {
        says: "go to the pane below",
        short: "pane below",
        run: (shell) => {
            (shell.owner ?? shell).panes?.go(shell, "j");
        },
    },
    "pane-up": {
        says: "go to the pane above",
        short: "pane above",
        run: (shell) => {
            (shell.owner ?? shell).panes?.go(shell, "k");
        },
    },
    "pane-right": {
        says: "go to the pane on the right",
        short: "pane right",
        run: (shell) => {
            (shell.owner ?? shell).panes?.go(shell, "l");
        },
    },
    /** Choose whom the comment at the cursor, or on its line in the review, reaches, or write one to whom's chosen: Space s. */
    "address": {
        says: "choose whom a comment reaches",
        short: "send to",
        run: (shell) => {
            (shell.owner ?? shell).comments.address(shell.owner === null ? null : shell.lineId());
        },
    },
    /** Hide the outline beside the document, or show it again: `\`. */
    /** Go to the dashboard's next tab, its next layout: `gt`, as vim's goes to its next tab page. */
    "tab-next": {
        says: "go to the next tab, the dashboard's next layout",
        short: "next tab",
        run: (shell) => {
            const tabs = (shell.owner ?? shell).tabs;
            if (tabs === null) {
                shell.say("the page has no tabs");
                return;
            }
            tabs.next();
        },
    },
    /** Go to the dashboard's previous tab: `gT`. */
    "tab-previous": {
        says: "go to the previous tab, the dashboard's previous layout",
        short: "previous tab",
        run: (shell) => {
            const tabs = (shell.owner ?? shell).tabs;
            if (tabs === null) {
                shell.say("the page has no tabs");
                return;
            }
            tabs.previous();
        },
    },
    "overview": {
        says: "hide the outline beside the document, or show it again",
        run: (shell) => {
            const owner = shell.owner ?? shell;
            if (owner.outline === null) {
                shell.say("the page has no outline");
                return;
            }
            owner.outline.toggle();
        },
    },
    /** Comment on the innermost block at the cursor whole, rather than on one of its lines: Space `c`. */
    "comment-whole": {
        says: "comment on the block the cursor is in, whole",
        short: "comment on it whole",
        run: (shell) => {
            shell.comments.commentWhole();
        },
    },
    /** Go to the next block that offers something to do, as an item, a concern or a landing, on the closed fold's line where one hides it: `]]`. */
    "item-next": {
        says: "go to the next thing that offers something to do",
        short: "next to do",
        run: (shell) => {
            went(shell, true, (node) => (node.block?.offers.length ?? 0) > 0, "thing to do", false);
        },
    },
    /** Go to the thing to do before the cursor: `[[`. */
    "item-previous": {
        says: "go to the thing to do before",
        short: "to do before",
        run: (shell) => {
            went(shell, false, (node) => (node.block?.offers.length ?? 0) > 0, "thing to do", false);
        },
    },
    /** Go to the next block that waits on the operator, opening what folds over it: `]a`. */
    "waiting-next": {
        says: "go to the next thing waiting on you",
        short: "next waiting on you",
        run: (shell) => {
            went(shell, true, (node) => node.block?.standing === "waiting", "thing waiting on you", true);
        },
    },
    /** Go to the thing waiting on the operator before the cursor: `[a`. */
    "waiting-previous": {
        says: "go to the thing waiting on you before",
        short: "waiting before",
        run: (shell) => {
            went(shell, false, (node) => node.block?.standing === "waiting", "thing waiting on you", true);
        },
    },
    /** Go to the next file's header, on a closed fold's line where one hides it: `]f`. */
    "file-next": {
        says: "go to the next file's header",
        short: "next file",
        run: (shell) => {
            went(shell, true, (node) => node.block?.block === "diff" || node.block?.block === "code", "file", false);
        },
    },
    /** Go to the file's header before the cursor: `[f`. */
    "file-previous": {
        says: "go to the file's header before",
        short: "file before",
        run: (shell) => {
            went(shell, false, (node) => node.block?.block === "diff" || node.block?.block === "code", "file", false);
        },
    },
    /** Go to the next stretch of a file that matters, a change or a mark, opening what folds over it: `]c`. */
    "change-next": {
        says: "go to the next line a change makes or a mark covers",
        short: "next change",
        run: (shell) => {
            changed(shell, true);
        },
    },
    /** Go to the stretch of a file that matters before the cursor: `[c`. */
    "change-previous": {
        says: "go to the line a change makes or a mark covers before",
        short: "change before",
        run: (shell) => {
            changed(shell, false);
        },
    },
    /** Go to what's cited under the cursor, else to where the block it's in lives, one level up: `gd`. */
    "go": {
        says: "go to what's cited under the cursor, else to where what it's on lives",
        short: "go there",
        run: (shell) => {
            const owner = shell.owner ?? shell;
            const referred = citedAt(owner) ?? homeAt(owner);
            if (referred === null) {
                owner.say("nothing here cites anything, nor lives anywhere else");
                return;
            }
            followed(owner, referred);
        },
    },
    /** Go to the next comment after the cursor, opening what folds over it: `]n`. */
    "comment-next": {
        says: "go to the next comment",
        short: "next comment",
        run: (shell) => {
            jumped(shell, true);
        },
    },
    /** Go to the comment before the cursor, opening what folds over it: `[n`. */
    "comment-previous": {
        says: "go to the comment before",
        short: "comment before",
        run: (shell) => {
            jumped(shell, false);
        },
    },
    /** Write every comment changed since it was last written to the draft at once: `:w`. */
    "draft-write": {
        says: "write the draft now",
        run: (shell) => {
            shell.comments.flush();
            shell.say("draft written");
        },
    },
/** Open every fold, as `zR` does. */
    palette: {
        says: "list every command with its keys, to run one",
        run: (shell) => {
            const owner = shell.owner ?? shell;
            const window = owner.window;
            if (window === null) {
                return;
            }
            const choices = [...vimBindings, ...verbBindings(owner.kinds.verbs.values())]
                .filter((bind) => bind.command !== "palette")
                .map((bind) => ({ name: `${said(bind.keys).padEnd(14)} ${commandOf(bind.command)?.says ?? ""}`, value: bind }));
            window.pick("Run a command…", choices, (bind) => {
                const command = commandOf(bind.command);
                if (command === undefined) {
                    return;
                }
                if (!bind.keys.includes("{kind}")) {
                    command.run(owner, { kind: null });
                    return;
                }
                const kinds = [...owner.kinds.folds.values()].map((kind) => ({ name: `${kind.letter}  ${kind.called}`, value: kind.letter }));
                window.pick(`${command.says}: which kind?`, kinds, (letter) => {
                    command.run(owner, { kind: letter });
                });
            });
        },
    },
    "open-all": {
        says: "open every fold",
        short: "open all",
        run: (shell) => {
            shell.level(true);
        },
    },
    /** Close every fold, as `zM` does. */
    "close-all": {
        says: "close every fold",
        short: "close all",
        run: (shell) => {
            shell.level(false);
        },
    },
    /** Open the next level of folds, as `zr` does: every fold whose kind's level is the shallowest still closed. */
    "open-more": {
        says: "open the next level of folds",
        short: "open a level",
        run: (shell) => {
            const closed = levels(shell, false);
            if (closed.length > 0) {
                shell.level(true, Math.min(...closed));
            }
        },
    },
    /** Close the deepest level of folds open, as `zm` does. */
    "close-more": {
        says: "close the deepest level of folds open",
        short: "close a level",
        run: (shell) => {
            const open = levels(shell, true);
            if (open.length > 0) {
                shell.level(false, Math.max(...open));
            }
        },
    },
};

/** What a verb's key does to the line of the review it's on: `done` sends the part, `decline` keeps it back, `toggle` flips which. */
const reviewing: Readonly<Record<string, boolean | null>> = { done: false, decline: true, toggle: null };

/**
 * Mark `verb` where `shell`'s cursor is, as Space and the verb's key does: in the document, on the innermost block
 * offering it, or every fold chosen that does; in the review, on the part of the draft its line is, sending it or
 * keeping it back.
 */
function marked(shell: Shell, verb: string): void {
    const owner = shell.owner;
    if (owner === null) {
        shell.marks.toggle(verb);
        return;
    }
    if (owner.window?.shell() !== shell || owner.window.role() !== "review") {
        shell.say("marks are made in the document");
        return;
    }
    const held = reviewing[verb];
    const id = shell.lineId();
    if (held === undefined || id === null) {
        shell.say(held === undefined ? `${verb} does nothing in the review: Space d sends a part, Space x keeps it back` : "no part of the draft here");
        return;
    }
    if (owner.marks.byId(id) !== null) {
        const now = owner.marks.hold(id, held);
        shell.say(now?.held === true ? "kept back: it stays in the draft" : "it goes at the next send");
        return;
    }
    owner.comments.hold(held, id);
}

/**
 * Keep back from sends what's at the cursor, or let it go: in the review, the part its line is; in the document, the
 * comment the cursor's in, else the mark on the innermost block holding the cursor that has one.
 */
function held(shell: Shell): void {
    if (shell.owner !== null) {
        marked(shell, "toggle");
        return;
    }
    if (shell.comments.partAt() !== null) {
        shell.comments.hold(null);
        return;
    }
    let node: Node | null = nodeAt(shell.document.root, shell.view.state.selection.main.head);
    while (node !== null && shell.marks.on(node) === null) {
        node = node.parent;
    }
    const mark = node === null ? null : shell.marks.on(node);
    if (mark === null) {
        shell.say("nothing here to keep back: a comment, or a block marked");
        return;
    }
    const now = shell.marks.hold(mark.id, null);
    shell.say(now?.held === true ? "kept back: it stays in the draft" : "it goes at the next send");
}

/**
 * Return the command a binding names: one of the shell's own, or `verb:` and a verb's name, which marks that verb on
 * what offers it where the cursor is; none where it names neither.
 */
export function commandOf(name: string): Command | undefined {
    const own = commands[name];
    if (own !== undefined || !name.startsWith("verb:")) {
        return own;
    }
    const verb = name.slice("verb:".length);
    return {
        says: `mark ${verb} on what offers it here, again to unmark; in the review, ${reviewing[verb] === undefined ? "nothing" : reviewing[verb] === false ? "send the part" : reviewing[verb] === true ? "keep the part back" : "send it or keep it back"}`,
        run: (shell) => {
            marked(shell, verb);
        },
    };
}

/** Say `keys` as the palette of commands shows them: Space, Ctrl, Enter and Esc by name, a kind's letter as `‹kind›`. */
export function said(keys: string): string {
    const named: readonly (readonly [string, string])[] = [
        ["<Space>", "Space "],
        ["<C-CR>", "Ctrl+Enter"],
        ["<C-k>", "Ctrl+K"],
        ["<CR>", "Enter"],
        ["<Esc>", "Esc"],
        ["{kind}", "‹kind›"],
    ];
    return named.reduce((text, [vim, shown]) => text.replaceAll(vim, shown), keys);
}

/** Move the cursor to the start of the next comment after it, or the last before it, opening every fold over it. */
function jumped(shell: Shell, forward: boolean): void {
    went(shell, forward, (node) => node.kind === "comment", "comment", true);
}

/**
 * Move the cursor to the start of the next node `wanted` takes after it, or the last before it, called `called` where
 * there's none: opening every fold over it where `opening`, else onto the summary line of the outermost closed fold
 * hiding it, which vim's motions never open.
 */
function went(shell: Shell, forward: boolean, wanted: (node: Node) => boolean, called: string, opening: boolean): void {
    const head = shell.view.state.selection.main.head;
    const starts = every(shell.document.root)
        .filter(wanted)
        .map((node) => {
            const hidden = opening ? null : shell.hiding(node);
            return { node, at: offsetOf(hidden ?? node), hidden };
        });
    const found = forward ? starts.find((each) => each.at > head) : starts.filter((each) => each.at < head).at(-1);
    if (found === undefined) {
        shell.say(`no ${called} ${forward ? "after" : "before"} the cursor`);
        return;
    }
    if (!opening) {
        shell.say(found.hidden === null ? null : `in a closed fold: za opens it`);
        shell.go(found.at);
        return;
    }
    const over: string[] = [];
    let at = found.node.parent;
    while (at !== null) {
        if (foldKind(at) !== null && !shell.isOpen(at)) {
            over.push(at.key);
        }
        at = at.parent;
    }
    if (over.length > 0) {
        shell.fold(over, true);
    }
    shell.go(offsetOf(found.node));
}

/**
 * Move the cursor to the first line of the next stretch of a file that matters after it, a change's lines or a mark's,
 * or of the last before it, opening every fold over it.
 */
function changed(shell: Shell, forward: boolean): void {
    const head = shell.view.state.selection.main.head;
    const starts = every(shell.document.root).flatMap((node) => {
        const looks = node.block === null ? null : looksOf(node.block, shell.kinds.marks);
        if (looks === null) {
            return [];
        }
        const lines = ownLines(node);
        return lines.flatMap((line, at) => (matters(looks[at] ?? null) && !matters(looks[at - 1] ?? null) ? [{ node, at: line.from }] : []));
    });
    const found = forward ? starts.find((each) => each.at > head) : starts.filter((each) => each.at < head).at(-1);
    if (found === undefined) {
        shell.say(`no change ${forward ? "after" : "before"} the cursor`);
        return;
    }
    const over: string[] = [];
    for (let at: Node | null = found.node; at !== null; at = at.parent) {
        if (foldKind(at) !== null && !shell.isOpen(at)) {
            over.push(at.key);
        }
    }
    if (over.length > 0) {
        shell.fold(over, true);
    }
    shell.go(found.at);
}

/**
 * Return what's cited where `shell`'s cursor is: what the innermost block holding it says its text cites (`refers`),
 * where the cursor's on what it's said as; else a span referring to a view the cursor's on; none where it's on neither.
 */
function citedAt(shell: Shell): Referred | null {
    const head = shell.view.state.selection.main.head;
    const line = shell.view.state.doc.lineAt(head);
    const column = head - line.from;
    for (let node: Node | null = nodeAt(shell.document.root, head); node !== null; node = node.parent) {
        const block = node.block;
        if (block?.block === "markdown") {
            for (const refer of block.refers) {
                for (let at = line.text.indexOf(refer.said); at !== -1; at = line.text.indexOf(refer.said, at + 1)) {
                    const after = line.text[at + refer.said.length] ?? "";
                    // A citation runs on no further: `@12` isn't `@123`'s.
                    if (column >= at && column < at + refer.said.length && !/[\w-]/.test(after)) {
                        return refer;
                    }
                }
            }
        }
        const spans = block?.block === "line" ? block.spans : block?.block === "fold" && offsetOf(node) === line.from ? block.summary : [];
        let start = 0;
        for (const span of spans) {
            if (span.refers !== null && column >= start && column < start + span.text.length) {
                return { said: span.text, viewing: span.refers, block: null };
            }
            start += span.text.length;
        }
        if (block !== null) {
            return null;
        }
    }
    return null;
}

/** Return where the innermost block holding `shell`'s cursor that says so lives (`home`); none where none does. */
function homeAt(shell: Shell): Referred | null {
    for (let node: Node | null = nodeAt(shell.document.root, shell.view.state.selection.main.head); node !== null; node = node.parent) {
        if (node.block?.home != null) {
            return node.block.home;
        }
    }
    return null;
}

/**
 * Go where `referred` is: to its block where the document shows it, opening the folds over it, vim's jump list keeping
 * where the cursor was for Ctrl+O; else open its view in the window.
 */
function followed(shell: Shell, referred: Referred): void {
    const head = shell.view.state.selection.main.head;
    const found = referred.block === null ? undefined : every(shell.document.root).find((node) => node.block?.id === referred.block && node.lines > 0);
    if (found === undefined) {
        shell.window?.view(referred.viewing, referred.said === "" ? referred.viewing.view : referred.said);
        return;
    }
    const over: string[] = [];
    for (let at = found.parent; at !== null; at = at.parent) {
        if (foldKind(at) !== null && !shell.isOpen(at)) {
            over.push(at.key);
        }
    }
    if (over.length > 0) {
        shell.fold(over, true);
    }
    const cm = getCM(shell.view);
    const to = offsetOf(found);
    if (cm !== null) {
        Vim.getVimGlobalState_().jumpList.add(cm as Parameters<typeof Vim.handleKey>[0], cm.posFromIndex(head), cm.posFromIndex(to));
    }
    shell.go(to);
    shell.say(referred.said === "" ? null : `at ${referred.said}`);
}

/** Return the levels of the folds open, or closed, in the shell's document. */
function levels(shell: Shell, open: boolean): number[] {
    return every(shell.document.root).flatMap((node) => {
        const kind = foldKind(node);
        const level = kind === null ? undefined : shell.kinds.folds.get(kind)?.level;
        return level !== undefined && shell.isOpen(node) === open ? [level] : [];
    });
}

/** vim's bindings of the shell's commands: what the `vim` keymap module binds, until its module sends them. */
export const vimBindings: readonly Bind[] = [
    { keys: "za", command: "fold-toggle", modes: ["normal", "visual"] },
    { keys: "zo", command: "fold-open", modes: ["normal", "visual"] },
    { keys: "zc", command: "fold-close", modes: ["normal", "visual"] },
    { keys: "zf{kind}", command: "fold-nearest", modes: ["normal"] },
    { keys: "<Space>f{kind}", command: "choose-nearest", modes: ["normal", "visual"] },
    { keys: "<Space>F{kind}", command: "choose-every", modes: ["normal", "visual"] },
    { keys: "<Esc>", command: "choose-none", modes: ["normal"] },
    { keys: "<C-CR>", command: "send", modes: ["normal", "insert"] },
    { keys: "<Space>c", command: "comment-whole", modes: ["normal"] },
    { keys: "<Space>h", command: "hold", modes: ["normal"] },
    { keys: "<Space>s", command: "address", modes: ["normal"] },
    { keys: "<CR>", command: "enter", modes: ["normal"] },
    { keys: "<Space>wh", command: "pane-left", modes: ["normal"] },
    { keys: "<Space>wj", command: "pane-down", modes: ["normal"] },
    { keys: "<Space>wk", command: "pane-up", modes: ["normal"] },
    { keys: "<Space>wl", command: "pane-right", modes: ["normal"] },
    { keys: "<Space>ww", command: "panes", modes: ["normal"] },
    { keys: "<C-k>", command: "palette", modes: ["normal"] },
    { keys: "\\", command: "overview", modes: ["normal"] },
    { keys: "]n", command: "comment-next", modes: ["normal"] },
    { keys: "]]", command: "item-next", modes: ["normal"] },
    { keys: "[[", command: "item-previous", modes: ["normal"] },
    { keys: "]a", command: "waiting-next", modes: ["normal"] },
    { keys: "[a", command: "waiting-previous", modes: ["normal"] },
    { keys: "gd", command: "go", modes: ["normal"] },
    { keys: "gt", command: "tab-next", modes: ["normal"] },
    { keys: "gT", command: "tab-previous", modes: ["normal"] },
    { keys: "]f", command: "file-next", modes: ["normal"] },
    { keys: "[f", command: "file-previous", modes: ["normal"] },
    { keys: "]c", command: "change-next", modes: ["normal"] },
    { keys: "[c", command: "change-previous", modes: ["normal"] },
    { keys: "[n", command: "comment-previous", modes: ["normal"] },
    { keys: ":w", command: "draft-write", modes: ["normal"] },
    { keys: "zR", command: "open-all", modes: ["normal"] },
    { keys: "zM", command: "close-all", modes: ["normal"] },
    { keys: "zr", command: "open-more", modes: ["normal"] },
    { keys: "zm", command: "close-more", modes: ["normal"] },
];

/**
 * Return the bindings of the verbs a project's modules declare, each Space and its letter, marking what offers it
 * where the cursor is (`verb:` and its name), in Normal mode and over a selection; a verb with no letter, or whose
 * letter the shell's own keys take after Space, as Space c writes a comment, gets none.
 */
export function verbBindings(verbs: Iterable<Verb>): Bind[] {
    const taken = new Set(vimBindings.map((bind) => bind.keys));
    return [...verbs].flatMap((verb) => {
        const keys = verb.letter === null ? null : `<Space>${verb.letter}`;
        return keys === null || taken.has(keys) ? [] : [{ keys, command: `verb:${verb.name}`, modes: ["normal", "visual"] as const }];
    });
}

/**
 * Thread `bindings` into vim's mode: each command an action of vim's, reached by its keys in its modes.
 *
 * vim's mappings are the page's, not one editor's, so a command finds the shell it runs in by its editor. Where a
 * binding starts with Space, the shell's leader, vim's own Space (a character right) is unbound, since vim acts on a
 * key that's bound whole before waiting for the keys after it.
 */
export function bindVim(bindings: readonly Bind[]): void {
    bindPaging();
    if (bindings.some((bind) => bind.keys.startsWith("<Space>"))) {
        // vim's own Space is bound in no mode of its own, which `unmap` reaches with no mode given; its declared type
        // asks for one, though what it does compares the mode given with the binding's, none matching none.
        (Vim.unmap as (keys: string, mode?: string) => unknown)("<Space>");
    }
    bindIndenting();
    for (const bind of bindings) {
        const run = commandOf(bind.command)?.run;
        if (run === undefined) {
            throw new Error(`a binding names \`${bind.command}\`, which isn't one of the shell's commands`);
        }
        const action = `lup:${bind.command}`;
        Vim.defineAction(action, (cm, args) => {
            const shell = (cm.cm6 as { state: { facet: (facet: typeof shells) => Shell | null } }).state.facet(shells);
            if (shell !== null) {
                run(shell, { kind: args.selectedCharacter ?? null });
            }
        });
        if (bind.keys.startsWith(":")) {
            // An ex command, as vim's own `:w` is: its name after the colon, run however it's abbreviated.
            const name = bind.keys.slice(1);
            Vim.defineEx(name, name, (cm: { cm6: { state: { facet: (facet: typeof shells) => Shell | null } } }) => {
                const shell = cm.cm6.state.facet(shells);
                if (shell !== null) {
                    run(shell, { kind: null });
                }
            });
            continue;
        }
        const keys = bind.keys.replace("{kind}", "<character>");
        for (const mode of bind.modes) {
            Vim.mapCommand(keys, "action", action, {}, { context: mode });
        }
    }
}

/**
 * Return the line `shell`'s cursor pages to from the line `from`, counted from 1, moving `count` lines that show, down
 * where `forward`, else up: never across the edge of an open fold of an outlined kind (a party, a file, an item) but as
 * its first step, and stopping once it's crossed one, so the cursor rests on the last line of what it was reading
 * before it goes on into the next.
 */
export function paged(shell: Shell, from: number, forward: boolean, count: number): number {
    const state = shell.view.state;
    const doc = state.doc;
    const folded = foldedRanges(state);
    const hidden = (line: number): boolean => {
        const start = doc.line(line).from;
        let inside = false;
        folded.between(start, start, (foldFrom, foldTo) => {
            inside ||= foldFrom < start && start <= foldTo;
        });
        return inside;
    };
    // The first line of each open outlined fold that shows, and the line after its last: where one ends and the next begins.
    const edges: number[] = [];
    for (const node of every(shell.document.root)) {
        const kind = foldKind(node);
        if (kind === null || shell.kinds.folds.get(kind)?.outlined !== true || node.lines < 2 || !shell.isOpen(node) || !shell.shows(node)) {
            continue;
        }
        const start = offsetOf(node);
        edges.push(doc.lineAt(start).number, doc.lineAt(start + node.size).number + 1);
    }
    let at = from;
    for (let moved = 0; moved < count; moved++) {
        let next = forward ? at + 1 : at - 1;
        while (next >= 1 && next <= doc.lines && hidden(next)) {
            next = forward ? next + 1 : next - 1;
        }
        if (next < 1 || next > doc.lines) {
            break;
        }
        const crossing = edges.some((edge) => (forward ? at < edge && edge <= next : next < edge && edge <= at));
        if (crossing && moved > 0) {
            break;
        }
        at = next;
        if (crossing) {
            break;
        }
    }
    return at;
}

/**
 * Bind vim's paging keys in Normal and Visual mode to page as the shell does (`paged`): Ctrl+D and Ctrl+U by half the
 * editor's height, Ctrl+F and Ctrl+B by its height less two lines, as vim pages; given a count, Ctrl+D and Ctrl+U move
 * that many lines, Ctrl+F and Ctrl+B that many pages. The view scrolls with the cursor, which keeps its place on the
 * screen, as vim's does.
 */
function bindPaging(): void {
    Vim.defineMotion("lup:page", (cm, head, args) => {
        const shell = (cm.cm6 as { state: { facet: (facet: typeof shells) => Shell | null } }).state.facet(shells);
        if (shell === null) {
            return head;
        }
        const { half } = args as { half?: boolean };
        const scroll = cm.getScrollInfo();
        const height = scroll.clientHeight / Math.max(cm.defaultTextHeight(), 1);
        const page = half === true ? height / 2 : height - 2;
        const count = Math.max(Math.round(args.repeatIsExplicit === true ? (half === true ? args.repeat : args.repeat * page) : page), 1);
        const line = paged(shell, head.line + 1, args.forward === true, count);
        const to = { line: line - 1, ch: Math.min(head.ch, shell.view.state.doc.line(line).length) };
        cm.scrollTo(null, scroll.top + cm.charCoords(to, "local").top - cm.charCoords(head, "local").top);
        return to;
    });
    for (const { keys, forward, half } of [
        { keys: "<C-d>", forward: true, half: true },
        { keys: "<C-u>", forward: false, half: true },
        { keys: "<C-f>", forward: true, half: false },
        { keys: "<C-b>", forward: false, half: false },
    ]) {
        for (const mode of ["normal", "visual"]) {
            Vim.mapCommand(keys, "motion", "lup:page", { forward, half, explicitRepeat: true }, { context: mode });
        }
    }
}

/** Say whether vim is in insert mode in `shell`'s editor. */
export function inserting(shell: Shell): boolean {
    const state = getCM(shell.view)?.state.vim as { insertMode?: boolean } | undefined;
    return state?.insertMode === true;
}
