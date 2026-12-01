"""The files that hold secrets, by their names: what a session's room never reads where its repository's git objects don't hold their content.

A module declares the names its project keeps secrets under, a `SecretFiles`
field, as it declares its room's packages; `Core` holds the names tools give
such files (`standard`), and every layer adds or drops one as it would any
selection: `SecretFiles.of(SecretFile(pattern="config/bot.toml", why="the
bot's token"))`. A pattern is a path from a worktree's root, matched whole
(`PurePath.full_match`), `**` for any directories. The project's plan carries
them to the machine from the commit the operator approved, so no room drops one
unless the operator approves a commit that does (`README.md` here, *What a room
hides*).
"""

from typing import override

from lup.core.declaration.grammar import Named
from lup.core.types import Model


class SecretFile(Model):
    """Files a project keeps a secret in, by the pattern of their paths from a worktree's root, and why."""

    pattern: str
    why: str


class SecretFiles(Named[SecretFile]):
    """The files a module's project keeps secrets in, each by its pattern."""

    @override
    def named(self, entry: SecretFile) -> str:
        return entry.pattern


def standard() -> list[SecretFile]:
    """Return the files that hold secrets by the names tools give them: the second lup's, which its rooms hid for months.

    Not npm's `.npmrc`, whose usual content is configuration, a token in it
    read from a variable, and which a project's own scratch holds to test npm
    with. A pattern whose last part starts and ends with a wildcard, as
    `*.tfstate.*.backup` doesn't, has every file's name matched in full, slowly.
    """
    dotenv = (
        "dotenv's files: `.env`, `.env.local`, dotenvx's `.env.keys`, direnv's `.envrc`"
    )
    keys = "private keys and certificates: mkcert's, Rails' `master.key`, a runtime's `daemon/control.key`"
    stores = "key stores: PKCS #12, Java's, Android's signing keys"
    ssh = "OpenSSH's key files, by their default names"
    terraform = "Terraform's variables and state, which hold secrets in plain text"
    logins = "a login kept in a file"
    return [
        SecretFile(pattern="**/.env*", why=dotenv),
        SecretFile(pattern="**/.dev.vars*", why="Cloudflare Wrangler's secrets"),
        SecretFile(pattern="**/*.pem", why=keys),
        SecretFile(pattern="**/*.key", why=keys),
        SecretFile(pattern="**/*.p12", why=stores),
        SecretFile(pattern="**/*.pfx", why=stores),
        SecretFile(pattern="**/*.jks", why=stores),
        SecretFile(pattern="**/*.keystore", why=stores),
        SecretFile(pattern="**/id_rsa*", why=ssh),
        SecretFile(pattern="**/id_ecdsa*", why=ssh),
        SecretFile(pattern="**/id_ed25519*", why=ssh),
        SecretFile(
            pattern="**/*credentials*.json",
            why="credentials in JSON: Google's `credentials.json`, a runtime's `.credentials.json`",
        ),
        SecretFile(
            pattern="**/client_secret*.json",
            why="the OAuth client Google's console downloads",
        ),
        SecretFile(
            pattern="**/*[sS]ervice*[aA]ccount*.json",
            why="a service account's key: Firebase's `serviceAccountKey.json`",
        ),
        SecretFile(pattern="**/.netrc", why=logins),
        SecretFile(pattern="**/.git-credentials", why=logins),
        SecretFile(pattern="**/.pypirc", why=logins),
        SecretFile(pattern="**/*.tfvars", why=terraform),
        SecretFile(pattern="**/*.tfvars.json", why=terraform),
        SecretFile(pattern="**/*.tfstate", why=terraform),
        SecretFile(pattern="**/*.tfstate.backup", why=terraform),
        SecretFile(pattern="**/*.tfstate.*.backup", why=terraform),
        SecretFile(pattern="**/.streamlit/secrets.toml", why="Streamlit's secrets"),
    ]
