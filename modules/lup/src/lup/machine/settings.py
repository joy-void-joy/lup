"""What the machine's parts read from the machine's own environment, as the loader handed it from the operator's terminal."""

from pathlib import Path

from pydantic import Field

from lup.core.types import Settings


class Lending(Settings):
    """What the machine lends a part holding it from its own environment: the operator's SSH agent."""

    ssh_auth_sock: Path | None = None
    """The operator's SSH agent's socket, where one runs: bound into the
    container of a part holding it (`SshAgent`)."""


class Configured(Settings):
    """Where the machine finds the operator's configuration, from its own environment."""

    xdg_config_home: Path = Field(default_factory=lambda: Path.home() / ".config")
    """The operator's configuration directory, where each repository's own
    layer is (`lup.core.declaration.layout.MachineLayout`), which its project
    is planned with."""
