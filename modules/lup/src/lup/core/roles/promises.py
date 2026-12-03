"""Roles' promises: what a module reading files can count on of what each path is.

They read each path's role through `lup role` and `lup roles`, over example
modules declaring roles of their own, and check the role a path's line names,
never the words beside it.
"""

import lup
from lup import (
    Blocks,
    Line,
    Module,
    Modules,
    Operator,
    Part,
    PathRole,
    PathRoles,
    Project,
)
from lup.core.roles import Listing, Placing
from lup.core.testing import Accepted, Started, Testing


class Corpus(Module):
    """A story's text, kept as data."""

    name = "corpus"
    roles: PathRoles = PathRoles.of(
        PathRole(pattern="corpus/**", role="data", why="the story's text")
    )


class Notes(Module):
    """Notes on the story, beside its text."""

    name = "notes"
    roles: PathRoles = PathRoles.of(
        PathRole(pattern="corpus/notes/**", role="docs", why="notes on the story")
    )


def storied() -> Project:
    """Return lup's default modules, then the corpus, then its notes."""
    return Project(modules=Modules.default().add(Corpus(), Notes()))


async def placed(started: Started, paths: list[str]) -> dict[str, str]:
    """Return the role `lup role` gives each of `paths`, read as the operator reads it."""
    answered = await started.view("core", "role", Placing(paths=paths), Operator())
    assert isinstance(answered, Accepted)
    assert isinstance(answered.output, Blocks)
    return {
        each.id.removeprefix("path:"): each.spans[0].text
        for each in answered.output.blocks
        if isinstance(each, Line)
    }


class RolesPromises(Part):
    """What a module reading files can count on of what each path is."""

    @lup.scenario
    async def a_path_is_what_the_last_pattern_matching_it_says(
        self, by: Testing
    ) -> None:
        """A path's role is the last pattern matching it in the declaration's order, so a module declared later says more than the core and the modules before it; a path no pattern matches is production code."""
        started = await by.started(storied())
        paths = [
            "corpus/chapter.txt",
            "corpus/tests/first.py",
            "corpus/notes/plan.txt",
            "elsewhere/tests/first.py",
            "elsewhere/reader.py",
        ]
        roles = await placed(started, paths)
        assert roles == {
            "corpus/chapter.txt": "data",
            "corpus/tests/first.py": "data",
            "corpus/notes/plan.txt": "docs",
            "elsewhere/tests/first.py": "test",
            "elsewhere/reader.py": "production",
        }

    @lup.scenario
    async def a_file_with_a_secrets_name_is_protected(self, by: Testing) -> None:
        """A file with a secret's name is protected, whatever role a module's pattern gives the paths around it."""
        started = await by.started(storied())
        paths = ["corpus/.env", "corpus/notes/id_ed25519"]
        roles = await placed(started, paths)
        assert roles == dict.fromkeys(paths, "protected")

    @lup.scenario
    async def every_projects_own_files_are_what_they_are(self, by: Testing) -> None:
        """With lup's defaults alone, a project's code is production, its promises and tests are tests, its Markdown is docs, a lockfile and installed packages are generated, `tmp/` is scratch, a manifest, a tool's settings and CI are protected, and `DESIGN.md` and `AGENTS.md` are the operator's."""
        started = await by.started(Project(modules=Modules.default()))
        expected = {
            "modules/app/src/app/reader.py": "production",
            "modules/app/src/app/promises.py": "test",
            "modules/app/src/app/page/src/promises.ts": "test",
            "tests/test_reader.py": "test",
            "modules/app/src/app/README.md": "docs",
            "uv.lock": "generated",
            "modules/app/src/app/page/pnpm-lock.yaml": "generated",
            "modules/app/src/app/page/node_modules/react/index.js": "generated",
            "tmp/probe.py": "scratch",
            "pyproject.toml": "protected",
            "modules/app/src/app/page/package.json": "protected",
            ".github/workflows/gate.yml": "protected",
            "lup_project.py": "protected",
            "DESIGN.md": "operator",
            "AGENTS.md": "operator",
        }
        roles = await placed(started, list(expected))
        assert roles == expected

    @lup.scenario
    async def roles_are_listed_in_the_order_they_are_read(self, by: Testing) -> None:
        """`lup roles` lists every pattern the project's modules declare, the core's first, each module's after the modules before it, and the files with a secret's name last, each protected."""
        started = await by.started(storied())
        answered = await started.view("core", "roles", Listing(), Operator())
        assert isinstance(answered, Accepted)
        assert isinstance(answered.output, Blocks)
        lines = [each for each in answered.output.blocks if isinstance(each, Line)]
        patterns = [each.spans[1].text.strip() for each in lines]
        assert patterns.index("**/*.md") < patterns.index("corpus/**")
        assert patterns.index("corpus/**") < patterns.index("corpus/notes/**")
        assert lines[-1].spans[0].text == "protected"
