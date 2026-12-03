"""The program a container runs: `python -m lup.core.environment.running`, what to do read as one JSON message from `LUP_ASKED`, or else its input.

Asked to plan, it prints the declaration's plan as JSON and ends; asked to
render a session's guidance, it prints it as JSON and ends; asked to start, it starts the parts named and answers calls on its socket until it's
stopped; asked to host, it starts the machine's own parts, on the operator's
machine, and carries every call until it's stopped.
"""

import asyncio
import sys

from pydantic import TypeAdapter

from lup.core.environment.running.container import served
from lup.core.environment.running.planning import planned
from lup.core.environment.running.programs import Local
from lup.core.environment.running.settings import Running
from lup.core.environment.told import rendered_at
from lup.core.running.wire import Asked, Host, Planning, Rendering, Start, read
from lup.machine.environment.machine import hosted


def main() -> None:
    """Do what the input asks: print a plan, or serve a project's parts until stopped."""
    told = Running().lup_asked
    text = told.encode() if told is not None else sys.stdin.buffer.read()
    asked = read(text, TypeAdapter[Asked](Asked))
    match asked:
        case Planning(root=root, declaration=declaration, layers=layers):
            sys.stdout.write(
                planned(root, declaration, layers).model_dump_json() + "\n"
            )
        case Rendering(root=root, declaration=declaration, agent=agent, room=room):
            guidance = asyncio.run(rendered_at(root, declaration, agent, room))
            sys.stdout.write(guidance.model_dump_json() + "\n")
        case Start():
            asyncio.run(served(asked))
        case Host():
            asyncio.run(hosted(asked, runs=Local()))


main()
