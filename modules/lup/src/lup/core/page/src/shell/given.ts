// A document given rather than read: what the page's own shells beside the document show, the window's and the
// outline's, answered as their root and answered again as it's given again, keeping no draft of their own.

import type { Blocks, Comment, Delivered, Draft, Marked, Viewing } from "../generated/read";
import type { Source } from "./shell";

/** A document given: answered as its root, and again each time it's given again; nothing kept as a draft. */
export class Given implements Source {
    #blocks: Blocks;
    readonly #answered = new Set<(blocks: Blocks) => void>();

    constructor(blocks: Blocks) {
        this.#blocks = blocks;
    }

    /** Show `blocks` in place of what's shown. */
    set(blocks: Blocks): void {
        this.#blocks = blocks;
        for (const answered of this.#answered) {
            answered(blocks);
        }
    }

    watch(_viewing: Viewing, answered: (blocks: Blocks) => void): () => void {
        this.#answered.add(answered);
        answered(this.#blocks);
        return () => {
            this.#answered.delete(answered);
        };
    }

    write(_comment: Comment): void {}

    mark(_marked: Marked): void {}

    seen(_viewing: Viewing, _block: string): void {}

    erase(_id: string): void {}

    send(): void {}

    drafts(_drafted: (draft: Draft) => void, _delivered: (delivered: Delivered) => void): () => void {
        return () => {};
    }

    reviews(_reviewed: (review: Blocks) => void): () => void {
        return () => {};
    }
}


/**
 * A view opened in the window, read through the document's own source: the window's root is the view, and what a
 * fold of it reads as it opens is read as the document reads it; nothing kept as a draft, as the window takes no
 * comment.
 */
export class Through implements Source {
    readonly #source: Source;
    readonly #viewing: Viewing;

    /** Read `viewing` as the window's root, and every other view, through `source`. */
    constructor(source: Source, viewing: Viewing) {
        this.#source = source;
        this.#viewing = viewing;
    }

    watch(viewing: Viewing, answered: (blocks: Blocks) => void): () => void {
        return this.#source.watch(viewing.module === null && viewing.view === "window" ? this.#viewing : viewing, answered);
    }

    write(_comment: Comment): void {}

    mark(_marked: Marked): void {}

    seen(_viewing: Viewing, _block: string): void {}

    erase(_id: string): void {}

    send(): void {}

    drafts(_drafted: (draft: Draft) => void, _delivered: (delivered: Delivered) => void): () => void {
        return () => {};
    }

    reviews(_reviewed: (review: Blocks) => void): () => void {
        return () => {};
    }
}
