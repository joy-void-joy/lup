// The frame around the document, as the second lup's dashboard had it: the header over the document saying where the
// cursor is, the path of folds it's in from the outermost, each with its kind's letter in its colour, and at its end
// what cites the line it's on; and the line of keys under it, the keys that do something where the cursor is, ending
// with the palette of every command; or, once a key that leads others is pressed, as Space is, each key that may
// follow it and what it does, as the second lup's panel of chords had them. Both are said again as the cursor moves, a
// key is pressed, the mode changes, or what's open or chosen does.

import { getCM } from "@replit/codemirror-vim";

import { counted, foldKind, nodeAt, ownLines, type Node } from "../document/tree";
import { commandOf, said, verbBindings, vimBindings } from "./keymap";
import { standings } from "./palette";
import { told } from "./ticking";
import type { Shell } from "./shell";

/** One key and what it does where the cursor is, as the line of keys says it. */
export interface Keyed {
    readonly keys: string;
    readonly does: string;
}

/** Return the folds the document's cursor is in, outermost first. */
export function where(shell: Shell): Node[] {
    const path: Node[] = [];
    let node: Node | null = nodeAt(shell.document.root, shell.view.state.selection.main.head);
    while (node !== null) {
        if (foldKind(node) !== null) {
            path.unshift(node);
        }
        node = node.parent;
    }
    return path;
}

/** Return the keys vim holds of a command begun in `shell`, as its bindings write them (`<Space>f`); none where none is. */
export function pending(shell: Shell): string {
    const vim = getCM(shell.view)?.state.vim as { insertMode?: boolean; inputState?: { keyBuffer?: string[] } } | null | undefined;
    return vim?.insertMode === true ? "" : (vim?.inputState?.keyBuffer ?? []).join("");
}

/** Return the first key of `keys`, as vim's bindings write them: a named key (`<Space>`), a fold kind's letter to type (`{kind}`), or a character. */
function firstKey(keys: string): string {
    const end = keys.indexOf(">");
    if (keys.startsWith("{kind}")) {
        return "{kind}";
    }
    return keys.startsWith("<") && end !== -1 ? keys.slice(0, end + 1) : keys.slice(0, 1);
}

/**
 * Return each key that may follow `begun`, the keys of a command begun, and what it does: a binding's own, a verb's
 * as what offers it here says it, the keys after it where it leads further, each fold kind's letter where the binding
 * takes one; then Esc. The shell's own bindings alone: what vim binds itself after `z` or `g` isn't listed.
 */
function following(shell: Shell, begun: string): Keyed[] {
    // The verbs first, what's done to what's here, then the shell's own keys.
    const bindings = [...verbBindings(shell.kinds.verbs.values()), ...vimBindings].filter(
        (bind) => bind.keys.startsWith(begun) && bind.keys.length > begun.length,
    );
    const next = new Map<string, Keyed>();
    for (const bind of bindings) {
        const rest = bind.keys.slice(begun.length);
        const key = firstKey(rest);
        if (key === "{kind}") {
            for (const kind of shell.kinds.folds.values()) {
                next.set(kind.letter, { keys: kind.letter, does: kind.called });
            }
            continue;
        }
        const shown = said(key).trim();
        if (rest !== key && rest !== `${key}{kind}`) {
            const after = bindings.filter((each) => each.keys.startsWith(`${begun}${key}`)).map((each) => said(firstKey(each.keys.slice(begun.length + key.length))).trim());
            next.set(shown, { keys: shown, does: `then ${[...new Set(after)].join(" ")}` });
            continue;
        }
        const verb = bind.command.startsWith("verb:") ? bind.command.slice("verb:".length) : null;
        const command = commandOf(bind.command);
        next.set(shown, { keys: shown, does: verb === null ? (command?.short ?? command?.says ?? bind.command) : verbHere(shell, verb) });
    }
    return [{ keys: said(begun).trim(), does: "then" }, ...next.values(), { keys: "Esc", does: "cancel" }];
}

/** Say what `verb`'s key does where `shell`'s cursor is: what the innermost block offering it there says, taking its mark off where it's marked; that nothing here offers it, where nothing does. */
function verbHere(shell: Shell, verb: string): string {
    const node = shell.marks.offeringHere(verb);
    const offer = node?.block?.offers.find((each) => each.verb === verb) ?? null;
    if (node === null || offer === null) {
        return `${verb}: nothing here`;
    }
    return shell.marks.on(node)?.offer.verb === verb ? `unmark ${offer.says}` : offer.says;
}

/** Return the keys that do something in `shell` where its cursor is, the palette of every command last; once a key leading others is pressed, those that may follow it. */
export function keysHere(shell: Shell): Keyed[] {
    const begun = pending(shell);
    if (begun !== "") {
        return following(shell, begun);
    }
    const owner = shell.owner ?? shell;
    const every: Keyed = { keys: "Ctrl+K", does: "every command" };
    const role = owner.window?.shell() === shell ? owner.window.role() : null;
    if (role === "review") {
        return [
            { keys: "Space d", does: "tick it" },
            { keys: "Space x", does: "untick it" },
            { keys: "Space h", does: "either" },
            { keys: "Space s", does: "send elsewhere" },
            { keys: "Ctrl+Enter", does: "send" },
            { keys: "Esc", does: "close" },
            every,
        ];
    }
    if (role === "pick") {
        return [{ keys: "/", does: "search" }, { keys: "Enter", does: "choose" }, { keys: "Esc", does: "close" }, every];
    }
    if (owner.outline?.shell === shell) {
        return [{ keys: "j k", does: "move, the document following" }, { keys: "Enter", does: "go there" }, { keys: "Space w l", does: "the document" }, every];
    }
    const vim = getCM(shell.view)?.state.vim as { insertMode?: boolean; visualMode?: boolean } | null | undefined;
    if (vim?.visualMode === true) {
        return [
            { keys: "Space d", does: "mark done on each selected" },
            { keys: "Space x", does: "decline each" },
            { keys: "c", does: "comment on the selection" },
            { keys: "za", does: "fold each" },
            { keys: "Space f", does: "choose a kind" },
            { keys: "Esc", does: "end it" },
        ];
    }
    if (vim?.insertMode === true) {
        return [
            { keys: "Esc", does: "end the comment" },
            { keys: "Ctrl+Enter", does: "end it" },
        ];
    }
    if (shell.comments.partAt() !== null) {
        return [
            { keys: "i", does: "write" },
            { keys: "dd", does: "take a line out" },
            { keys: "Space s", does: "send to" },
            { keys: "Space h", does: "keep back" },
            { keys: "]n", does: "next comment" },
            { keys: "Ctrl+Enter", does: "review the draft" },
            every,
        ];
    }
    const fold = shell.foldAt();
    const atSummary = fold !== null && nodeAt(shell.document.root, shell.view.state.selection.main.head) === fold;
    return [
        ...(atSummary ? [{ keys: "za", does: shell.isOpen(fold) ? "close" : "open" }] : []),
        ...offeredHere(shell),
        { keys: "o", does: "comment" },
        { keys: "c", does: "comment on a passage" },
        { keys: "Space f", does: "choose a fold" },
        { keys: "Ctrl+Enter", does: "review the draft" },
        every,
    ];
}

/** Return each verb's key that marks something where `shell`'s cursor is, saying what it does there, or that it unmarks it. */
function offeredHere(shell: Shell): Keyed[] {
    return verbBindings(shell.kinds.verbs.values()).flatMap((bind) => {
        const verb = bind.command.slice("verb:".length);
        return shell.marks.offeringHere(verb) === null ? [] : [{ keys: said(bind.keys).trim(), does: verbHere(shell, verb) }];
    });
}

/** Return `text` as the header shows what's said aside: muted, after a dot. */
function aside(text: string): HTMLElement {
    const said = document.createElement("span");
    said.className = "lup-where-aside";
    said.textContent = ` · ${text}`;
    return said;
}

/** Return what `node`'s block says aside, as the header shows it after its line, what ticks as it says now. */
function asideOf(node: Node): HTMLElement[] {
    const now = Date.now();
    return (node.block?.aside ?? [])
        .map((span) => told(span, now))
        .filter((text) => text !== "")
        .map(aside);
}

/**
 * Return what cites the line of `node`'s block at `position`, or the line a comment there is under: its nearest anchor
 * at that line or before it, else its first; none where nothing cites the block's lines.
 */
export function citedAt(node: Node, position: number): string | null {
    const anchors = node.block?.block === "markdown" ? node.block.anchors : [];
    const line = ownLines(node).findLastIndex((each) => each.from <= position);
    return (anchors.findLast((each) => each.line <= line) ?? anchors[0])?.cited ?? null;
}

/** Return the innermost block the cursor of `shell` is in; none where it's in none. */
function innermostBlock(shell: Shell): Node | null {
    let node: Node | null = nodeAt(shell.document.root, shell.view.state.selection.main.head);
    while (node !== null && node.block === null) {
        node = node.parent;
    }
    return node;
}

/** Draw where `shell`'s cursor is in `header`, and the keys that do something there in `keys`. */
export function framed(shell: Shell, header: HTMLElement | null, keys: HTMLElement | null): void {
    if (header !== null) {
        const parts = where(shell).map((node) => {
            const kind = foldKind(node);
            const declared = kind === null ? undefined : shell.kinds.folds.get(kind);
            const part = document.createElement("span");
            part.className = "lup-where-part";
            const letter = document.createElement("b");
            letter.className = "lup-where-letter";
            letter.textContent = declared?.letter ?? "";
            letter.style.color = `var(--lup-${declared?.colour ?? "muted"})`;
            const said = document.createElement("span");
            // A run of a file's unchanged lines is said by how many it holds, its first line being the file's.
            said.textContent = node.kind === "lines" ? counted(node.head.length, "unchanged line") : (node.head[0] ?? "");
            const standing = node.block?.standing ?? null;
            if (standing !== null) {
                const glyph = document.createElement("span");
                glyph.textContent = `${standings[standing]} `;
                glyph.style.color = `var(--lup-${standing})`;
                part.append(letter, glyph, said);
            } else {
                part.append(letter, said);
            }
            part.append(...asideOf(node));
            return part;
        });
        // What cites the line the cursor is on, as an item's part is, at the header's end in a place of its own, so
        // the folds before it stay put as the cursor goes from line to line; what the block says aside is after its
        // line in the document.
        const on = innermostBlock(shell);
        const cited = document.createElement("span");
        cited.className = "lup-where-cited";
        cited.textContent = (on === null ? null : citedAt(on, shell.view.state.selection.main.head)) ?? "";
        header.replaceChildren(...parts, cited);
    }
    if (keys !== null) {
        // Once a key leading others is pressed, every key that may follow shows, the line wrapping where they don't fit.
        keys.classList.toggle("lup-keys-chord", pending(shell) !== "");
        keys.replaceChildren(
            ...keysHere(shell).map((each) => {
                const item = document.createElement("span");
                item.className = "lup-keys-item";
                const key = document.createElement("kbd");
                key.textContent = each.keys;
                item.append(key, ` ${each.does}`);
                return item;
            }),
        );
    }
}
