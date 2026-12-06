"""Notices: a notice on the operator's desktop when something comes to wait on them, so a question doesn't sit unseen.

What waits on the operator is the inbox's word (`lup/inbox/README.md`, *Where
each stands*): an item for them whose kind waits, unanswered and not
withdrawn, a module's own kind among them, as a landing or an approval; and a
concern its agent says is done. Whenever something comes to wait, in any
repository the machine runs, a notice says who and what, in a line:

    @tab-fix in harmon asks
    @412: Which keymap should the page bind by default?

The home repository's declaration selects the module beside `Hosting`, as
lup's own does (`Modules.default().add(Hosting(), Notices())`), and its
settings say how bursts are paced (`Notices.gathering`, `Notices.spacing`).
`lup notices noticed` reads what was noticed, and why there are no notices,
or no clicks, where that's so. Its decisions:
- **It runs on the operator's machine** (`machine=True`): a container can't
  reach the desktop's session bus. It hears what waits by reading it from the
  inbox every couple of seconds (`Inboxes.awaiting`, the machine's alone),
  which reads it again only once the store has taken a write since, rather
  than holding a call open on it.
- **What comes together is one notice,** and notices are spaced, so a burst
  never floods: what comes to wait waits a moment to gather, and a minute
  apart from the notice before (`Noticing`). A notice of several says how
  many, then a line each.
- **Nothing is noticed twice,** across the machine's restarts too: each wait
  is kept as noticed before its notice is raised, in the part's data. A
  notice that fails is lost rather than raised again, said once in the
  machine's log until one goes.
- **Nothing is noticed for what the operator did themselves,** as an approval
  `lup` asks for at their terminal (`lup.inbox.Item.their_own`), nor for what
  was answered before its notice: what doesn't wait when it's read isn't
  noticed.
- **A click opens the dashboard** where the notification server takes one
  (its `actions` capability, asked with `busctl` before each notice), opened
  with `xdg-open` at its address without its token, which the browser keeps.
  A server without actions is offered none, the specification leaving what it
  does with one to it.
- **Each program is optional, held by the part running it** (`Desktop`,
  `notify-send`; `Clicks`, `busctl` and `xdg-open`): a machine lacking one
  runs without that part, the machine saying once as it starts why, and what
  waits still waits in the dashboard.
"""

from lup.notices.said import (
    Nothing,
    Noticed,
    NoticedWait,
    Offered,
    Raised,
    Raising,
    Wait,
)

__all__ = [
    "Nothing",
    "Noticed",
    "NoticedWait",
    "Offered",
    "Raised",
    "Raising",
    "Wait",
]
