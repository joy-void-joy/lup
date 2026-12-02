// The page: the server's socket, and the dashboard's layouts once the server names them, each in a tab of its own.

import { Dashboard, Laid, tabsOf } from "./shell/layout";
import { look, overview, type Shell } from "./shell/shell";
import { defineClipboard } from "./shell/clipboard";
import { bindVim, verbBindings, vimBindings } from "./shell/keymap";
import { margin, placeholder } from "./shell/margin";
import { painted } from "./shell/palette";
import { closed, remembered, Server } from "./server";
import "./theme.css";

painted(document.documentElement);
const parent = document.getElementById("root");
const token = remembered(location.hash, localStorage);
history.replaceState(null, "", location.pathname);

const said = document.createElement("div");
said.className = "lup-said";
parent?.append(said);

const server: Server = new Server(
    `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/socket`,
    token,
    (opened) => {
        const root = opened.root;
        if (root === null || parent === null) {
            said.textContent = "The home repository's declaration names no document.";
            return;
        }
        // The shell's keys, and Space and each verb's letter as the project's modules declare them, once the page knows them.
        bindVim([...vimBindings, ...verbBindings(opened.looks.verbs.map((each) => each.kind))]);
        // The dashboard's tabs, one for each layout its project's modules declare, the address saying which shows.
        const dashboard = new Dashboard(parent, tabsOf(opened.looks, opened.repository), location.pathname, (into, layout, tabs) =>
            new Laid(into, layout, opened.looks, server, root, { extensions: [look, margin(), placeholder], outlining: [look, overview], tabs }),
        );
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
    },
);
