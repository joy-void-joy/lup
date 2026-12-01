"""The room's `uv`: each project's environment of the room's own, placed by the project uv acts on.

The machine writes a `uv` among the session's own files, first on the room's
`PATH` before the image's (`launcher`), which runs this file by its path with
the machine's Python, isolated (`-I`), on the standard library alone, so a call
costs a Python start rather than importing lup's package. It asks the image's uv
which project it would act on from the working directory (`uv workspace dir`),
and runs that uv in its own place with `UV_PROJECT_ENVIRONMENT` naming that
project's environment among the session's (`environment`): the worktree's, and
a scratch project's under `tmp/` or in `/tmp` beside it, each its own. They sit
beside uv's cache in one mount, so their files are links into the cache, and
none is a `.venv` inside the repository, which the operator's own uv would run.
Outside a project the variable is left out, and uv works as it would.

A variable set already, by whoever runs uv, is kept as it is. A `--project` or
`--directory` given to uv isn't read: the working directory's project wins, so
run uv from the project's directory.
"""

import hashlib
import os
import shlex

# lup: ignore("subprocess", why="run by path on the standard library alone, so a call to uv in a room costs a Python start rather than importing lup's package, which `lup.core.programs` needs")
import subprocess
import sys
from pathlib import Path
from typing import NoReturn

VARIABLE = "UV_PROJECT_ENVIRONMENT"
"""The variable uv reads a project's environment from."""


def environment(environments: Path, project: Path) -> Path:
    """Return the environment of the project whose root is `project` among a session's `environments`: a directory named by the project's own name, which says whose it is, and a digest of its path, so two projects of one name each have their own.

    >>> environment(Path("/rooms/harmon/environments/s1"), Path("/srv/harmon.git/tree/dev"))
    PosixPath('/rooms/harmon/environments/s1/dev-0af135e16495611f')
    """
    digest = hashlib.blake2b(str(project).encode(), digest_size=8).hexdigest()
    return environments / f"{project.name}-{digest}"


def launcher(python: Path, environments: Path, uv: Path) -> str:
    """Return the room's `uv`: a script running this file by its path with the machine's `python`, mounted at its own path, given the session's `environments` and the image's `uv`.

    >>> print(launcher(Path("/srv/lup/bin/python"), Path("/e"), Path("/usr/bin/uv")), end="")  # doctest: +ELLIPSIS
    #!/bin/sh
    exec /srv/lup/bin/python -I .../lup/machine/rooms/environments.py /e /usr/bin/uv "$@"
    """
    command = shlex.join([str(python), "-I", __file__, str(environments), str(uv)])
    return f'#!/bin/sh\nexec {command} "$@"\n'


def project(uv: Path) -> Path | None:
    """Return the root of the project `uv` would act on from the working directory, as it says it; none where it acts on none."""
    try:
        ran = subprocess.run(
            [str(uv), "workspace", "dir"],
            # A held session's input is its socket, which nothing but its
            # runtime is to hold.
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    said = ran.stdout.strip()
    return Path(said) if ran.returncode == 0 and said else None


def placed(
    environments: Path, root: Path | None, given: dict[str, str]
) -> dict[str, str]:
    """Return the variables to run uv with, acting on the project whose root is `root`: `given`, with that project's environment among `environments` where none was set already; left out where uv acts on no project.

    >>> placed(Path("/e"), Path("/srv/app"), {"PATH": "/bin"})[VARIABLE]
    '/e/app-c6a3f113bd82d05c'
    >>> placed(Path("/e"), Path("/srv/app"), {VARIABLE: "/mine"})[VARIABLE]
    '/mine'
    >>> placed(Path("/e"), None, {"PATH": "/bin", VARIABLE: ""})
    {'PATH': '/bin'}
    """
    if given.get(VARIABLE):
        return given
    if root is None:
        return {name: value for name, value in given.items() if name != VARIABLE}
    return {**given, VARIABLE: str(environment(environments, root))}


def main() -> NoReturn:
    """Run the image's uv in this program's place, as the launcher's arguments name it, with the arguments it's given and the environment of the project it acts on."""
    environments, uv, *arguments = sys.argv[1:]
    # lup: ignore("os-environ", why="what's passed on is the caller's whole environment, one variable added, on the standard library alone; nothing is read from it but that variable")
    given = dict(os.environ)
    variables = placed(Path(environments), project(Path(uv)), given)
    # lup: ignore("os-shell", why="uv takes this program's place, as the program it stands in for, its input and output the caller's")
    os.execve(uv, [uv, *arguments], variables)


if __name__ == "__main__":
    main()
