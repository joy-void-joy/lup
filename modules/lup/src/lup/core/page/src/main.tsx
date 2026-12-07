// The page: the server's socket, and the dashboard's layouts once the server names them, each in a tab of its own.

import { Dashboard, Laid, tabsOf } from "./shell/layout";
import { look, overview, type Shell, type Tabbing } from "./shell/shell";
import { defineClipboard } from "./shell/clipboard";
import { bindVim, verbBindings, vimBindings } from "./shell/keymap";
import { margin, placeholder } from "./shell/margin";
import { painted } from "./shell/palette";
import { stack } from "./shell/stack";
import { arrived } from "./shell/arrived";
import type { Opened } from "./generated/read";
import { closed, remembered, Server } from "./server";
import "./theme.css";

painted(document.documentElement);
const parent = document.getElementById("root");
const token = remembered(location.hash, localStorage);
history.replaceState(null, "", location.pathname);

const said = document.createElement("div");
said.className = "lup-said";
parent?.append(said);

const url = `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/socket`;
/** The dashboard once it's drawn, which says on its top line whether the page is live. */
let shown: Dashboard | null = null;

const server: Server = new Server(
    url,
    token,
    (opened) => {
        const root = opened.root;
        if (root === null || parent === null) {
            said.textContent = "The home repository's declaration names no document.";
            return;
        }
        // The shell's keys, and Space and each verb's letter as the project's modules declare them, once the page knows them.
        bindVim([...vimBindings, ...verbBindings(opened.looks.verbs.map((each) => each.kind))]);
        // The dashboard's tabs, one for each layout of each project it serves, the address saying which shows. A
        // project other than the home repository's is read through a socket of its own, opened as its first tab
        // shows, which says its kinds, its layouts and its document; each socket a project's alone.
        const drawing = (tabs: Tabbing) => ({ extensions: [look, margin(), placeholder, stack(), arrived()], outlining: [look, overview], tabs });
        const projects = new Map<string, Promise<{ readonly server: Server; readonly opened: Opened }>>();
        const project = (repository: string) => {
            let found = projects.get(repository);
            if (found === undefined) {
                found = new Promise((resolve) => {
                    const their: Server = new Server(
                        url,
                        token,
                        (told) => {
                            bindVim([...vimBindings, ...verbBindings([...opened.looks.verbs, ...told.looks.verbs].map((each) => each.kind))]);
                            resolve({ server: their, opened: told });
                        },
                        (refusal) => {
                            said.textContent = refusal.reason;
                        },
                        (code) => {
                            said.textContent = closed(code, localStorage);
                        },
                        repository,
                    );
                });
                projects.set(repository, found);
            }
            return found;
        };
        const dashboard = new Dashboard(parent, tabsOf(opened.looks, opened.repository, opened.elsewhere), location.pathname, (into, tab, tabs) => {
            if (tab.repository === null) {
                return new Laid(into, tab.owned.kind, opened.looks, server, root, drawing(tabs));
            }
            return project(tab.repository).then(
                (their) => new Laid(into, tab.owned.kind, their.opened.looks, their.server, their.opened.root ?? root, drawing(tabs)),
            );
        });
        shown = dashboard;
        const keyed = (): Shell | null => {
            const shells = dashboard.shown()?.shells() ?? [];
            return shells.find((each) => each.view.hasFocus) ?? shells[0] ?? null;
        };
        // vim's `+` and `*` registers are the system clipboard, where the browser lets the page reach it.
        defineClipboard({
            clipboard: () => (isSecureContext ? navigator.clipboard : null),
            tell: (text) => {
                keyed()?.say(text);
            },
        });
        // The draft is the core's, so a closed tab loses nothing written to it: what's typed in the pause before it's
        // written is written as the tab closes, the browser asked to wait where there was some.
        addEventListener("beforeunload", (event) => {
            const unwritten = dashboard
                .drawn()
                .flatMap((laid) => laid.shells())
                .filter((each) => each.comments.unwritten());
            for (const each of unwritten) {
                each.comments.flush();
            }
            if (unwritten.length > 0) {
                event.preventDefault();
            }
        });
    },
    (refused) => {
        said.textContent = refused.reason;
    },
    (code) => {
        said.textContent = closed(code, localStorage);
        shown?.connected(false);
    },
);
