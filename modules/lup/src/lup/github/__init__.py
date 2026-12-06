"""GitHub: the tools sessions act on GitHub through, with the operator's own login, within what the project's declaration allows.

Agents read and search issues and pull requests of any repository the
operator's login can read, and write to the project's own alone: file an issue,
edit one, close or reopen it, comment, edit a comment, and open a pull request
from a pushed branch. A project drops what it doesn't allow from
`GitHub.actions`, and puts its forge's module in this one's place where it isn't
on GitHub. Its decisions:
- **The operator's own login, as `gh` on their machine has it,** read as the
  part starts, so a login they renew is the one the next start uses: no token
  of lup's to make (`DESIGN.md`, *Defaults*). It's held by one part in a
  container of its own, from the commit the operator approved (`Forge`).
- **No merge and no approval:** either would show the operator's name on a
  decision they didn't make. Work lands through `land`, and what reaches the
  release branch is theirs.
- **What it would post is told at `Publishing` first,** so a part guarding what
  leaves under the operator's name, `private`'s, refuses it before it's
  posted.
"""
