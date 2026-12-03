"""Guidance's library side: the door a module's section of what a session is told goes behind, the guidance its sections render to, and the core's own section.

`lup` re-exports the door (`lup.guidance`) and its error; rendering every
module's section as a session starts is the environment's
(`lup.core.environment.told`). Named apart from the door, which `lup` binds as
`lup.guidance`. Its reasons are in `README.md` here.

What every session needs is said by the module owning it, once: the core how
the guidance stands, how lup's tools are found and what the room holds and
hides (`Bearings`); the inbox how to work with the operator, with its tools;
the gate, landing, `remote` and `github` theirs. A section names a tool by its
method (`{Speaking.ask}`), which renders as the tool's name and is refused
where the session's room doesn't offer it, so no section sends a session
looking for a tool that isn't there; every tool lup's own modules offer an
agent is named by one. A session's start lists each other tool its agent may
call, by its name and summary, the machine's own among them
(`Guidance.offering`), so each is named once in what a session reads.
"""
