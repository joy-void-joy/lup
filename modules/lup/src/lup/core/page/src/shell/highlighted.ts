// A file's lines highlighted by its language, as the second lup's review highlighted them: each side of a file a
// `Diff` or a `Code` shows parsed whole by the language its path names, once, the first time a line of it is drawn,
// and each line given its tokens' classes (`tok-keyword`, `tok-string`, …), which the editor's look colours. A path
// no language here reads is drawn as it is.

import { javascript } from "@codemirror/lang-javascript";
import { json } from "@codemirror/lang-json";
import { python } from "@codemirror/lang-python";
import { StreamLanguage, type Language } from "@codemirror/language";
import { shell } from "@codemirror/legacy-modes/mode/shell";
import { toml } from "@codemirror/legacy-modes/mode/toml";
import { yaml } from "@codemirror/legacy-modes/mode/yaml";
import { classHighlighter, highlightTree } from "@lezer/highlight";

import type { Block } from "../generated/read";
import { linesOf } from "../document/tree";

/** A run of a line's text a token covers, from its start, and the classes it's drawn with. */
export interface Token {
    readonly from: number;
    readonly to: number;
    readonly classes: string;
}

/** The languages a file's path names by its suffix, each made the first time it's asked for. */
const languages: Readonly<Record<string, () => Language>> = {
    py: () => python().language,
    pyi: () => python().language,
    js: () => javascript().language,
    mjs: () => javascript().language,
    cjs: () => javascript().language,
    jsx: () => javascript({ jsx: true }).language,
    ts: () => javascript({ typescript: true }).language,
    mts: () => javascript({ typescript: true }).language,
    tsx: () => javascript({ typescript: true, jsx: true }).language,
    json: () => json().language,
    toml: () => StreamLanguage.define(toml),
    yaml: () => StreamLanguage.define(yaml),
    yml: () => StreamLanguage.define(yaml),
    sh: () => StreamLanguage.define(shell),
    bash: () => StreamLanguage.define(shell),
};

const made = new Map<string, Language>();

/** Return the language `path` is written in, by its suffix; none where no language here reads it. */
export function languageOf(path: string): Language | null {
    const dot = path.lastIndexOf(".");
    const suffix = dot === -1 ? "" : path.slice(dot + 1).toLowerCase();
    const making = languages[suffix];
    if (making === undefined) {
        return null;
    }
    let language = made.get(suffix);
    if (language === undefined) {
        language = making();
        made.set(suffix, language);
    }
    return language;
}

/** Return `text`'s tokens, a list for each of its lines, by `language`. */
function tokenized(text: string, language: Language): Token[][] {
    const lines = linesOf(text);
    const starts: number[] = [];
    let at = 0;
    for (const line of lines) {
        starts.push(at);
        at += line.length + 1;
    }
    const byLine: Token[][] = lines.map(() => []);
    let line = 0;
    highlightTree(language.parser.parse(text), classHighlighter, (from, to, classes) => {
        while (line + 1 < starts.length && (starts[line + 1] ?? Number.POSITIVE_INFINITY) <= from) {
            line += 1;
        }
        // A token running over several lines is drawn on each of them.
        let each = line;
        while (each < lines.length && (starts[each] ?? 0) < to) {
            const start = starts[each] ?? 0;
            const length = lines[each]?.length ?? 0;
            const begins = Math.max(from, start) - start;
            const ends = Math.min(to, start + length) - start;
            if (ends > begins) {
                byLine[each]?.push({ from: begins, to: ends, classes });
            }
            each += 1;
        }
    });
    return byLine;
}

/** Each file's sides' tokens, by its block, worked out the first time a line of the side is drawn. */
const sides = new WeakMap<Block, { before?: Token[][] | null; after?: Token[][] | null }>();

/** Return the tokens of line `number`, from 1, of `block`'s file, on the side it's on: as it was, for a line a change removes; none where its language isn't known, or the side isn't text. */
export function tokensOf(block: Block, side: "before" | "after", number: number): readonly Token[] {
    if (block.block !== "diff" && block.block !== "code") {
        return [];
    }
    let known = sides.get(block);
    if (known === undefined) {
        known = {};
        sides.set(block, known);
    }
    let lines = known[side];
    if (lines === undefined) {
        const language = languageOf(block.path);
        const content = block.block === "code" ? { kind: "text" as const, text: block.text } : side === "before" ? block.before : block.after;
        lines = language === null || content?.kind !== "text" ? null : tokenized(content.text, language);
        known[side] = lines;
    }
    return lines?.[number - 1] ?? [];
}
