"""Write, on standard output, what the page reads from the core as JSON Schema (`schema`), the kinds the core declares (`looks`), or how the core says a time since a moment (`times`): the page's types are generated from the first (`package.json`'s `types`), its promises lay their blocks out with the second and hold the page to the third, so none can drift from the core."""

import json
import sys

from pydantic import JsonValue

from lup.core.environment.shell.server import described
from lup.core.module import Core
from lup.core.shell.blocks import passed
from lup.core.shell.looks import Looks


def main() -> None:
    """Write what the argument names: `schema` or `looks`."""
    match sys.argv[1:]:
        case ["schema"]:
            sys.stdout.write(described())
        case ["looks"]:
            sys.stdout.write(Looks.of([Core()]).model_dump_json(indent=2))
        case ["times"]:
            sys.stdout.write(json.dumps(times(), indent=2))
        case _:
            sys.exit("described.py takes `schema`, `looks` or `times`")


def times() -> list[dict[str, JsonValue]]:
    """Return how the text form says each of a range of times since a moment, edges among them, which the page's promises hold it to say alike."""
    seconds = [0, 1, 59, 60, 61, 119, 3599, 3600, 3601, 86399, 86400, 172800, 2592000]
    return [{"seconds": each, "said": passed(each)} for each in seconds]


# Run as a script by the page's build; imported, as the gate's doctests import
# every file of lup's package, it writes nothing.
if __name__ == "__main__":
    main()
