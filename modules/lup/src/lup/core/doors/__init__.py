"""The doors: what a module's methods are reached through, who may call each, and the parts holding them.

A module is made of parts, classes deriving from `Part` that it lists in its
`parts` field. A part puts its methods behind doors, each door saying who
calls the method, what it takes and what it returns, and it's made once where
it runs:

>>> import lup
>>> from lup import Agent, Model, Module, Operator, Part, Parts, Secret
>>> class Said(Model):
...     '''What to post.'''
...
...     text: str
>>> class Announced(lup.Done):
...     '''What was announced.'''
...
...     line = "announced {text}"
...     text: str
>>> class Bot(Part):
...     '''The bot, connected as long as it runs.'''
...
...     module: Chat
...     token: Secret
...     posted: int = 0
...
...     @lup.on(lup.Starting)
...     async def connect(self, starting: lup.Starting) -> None:
...         '''Connect, and stay connected while the part runs.'''
...
...     @lup.service
...     async def post(self, said: Said) -> None:
...         '''Post what's said.'''
...         self.posted += 1
...
...     @lup.tool
...     async def say(self, said: Said, by: Agent) -> str:
...         '''Say something, as the bot.'''
...         await self.post(said)
...         return "sent"
>>> class Commands(Part):
...     '''What the operator runs.'''
...
...     @lup.command
...     async def announce(self, said: Said, by: Operator) -> Announced:
...         '''Announce something, through the bot.'''
...         await Bot.post(said)
...         return Announced(text=said.text)
>>> class Chat(Module):
...     '''Talking in a channel.'''
...
...     name = "chat"
...     parts: Parts = Parts.of(Bot, Commands)
>>> Bot.holds().secrets
['token']

An agent calls a tool, through MCP; code calls a service as a plain call
(`await Bot.post(said)`), carried to wherever its part runs; whoever runs the
command line runs a command, as does the operator's key on what a view offers;
and lup runs a hook at its event. A method's `by` says who may call it and
hands it the caller; left out, its door's default may: an agent for a tool,
the project's own code for a service, while a command always says. This
package is what a module's code imports, re-exported by `lup`; serving and
calling the methods is the environment's (`lup.core.environment.doors`), which
nothing here imports. Its decisions:
- **A door exists only where the contract differs:** who calls a method, what
  it takes, what it returns. A promise, a view and a section of guidance have
  doors of their own, each a class deriving from `Door` (`door.py`).
- **A method is held to its door twice:** pyright holds it to the contract
  each door is typed with, and the door checks it again as it's put on, for
  code pyright doesn't hold, failing the declaration's load. A door reads the
  method's annotations at run time, so an import only they use can't sit under
  `TYPE_CHECKING`.
- **Whoever carries a call vouches for its caller,** from where the call came,
  never from what the caller says of itself, and who calls is checked before
  every call: a room calls for its own session's agents alone (`Agent.of`).
- **Nothing a caller sends makes a call raise:** each call answers `Accepted`
  or `Refused`, saying by name what a refusal is about, so whatever relays a
  call relays a refusal rather than catching errors.
- **A command takes everything as arguments,** so one run without what it
  needs is refused at once, and an agent or a test running it fails rather
  than hangs. It answers a `Done`, its data and one line said of it, a
  template over its fields, so the line says nothing the data doesn't hold.
- **A part is made once where it runs,** keeping what it holds between calls;
  what must outlast it goes in the core's store. What it holds says where it
  runs: holding nothing, in its project's container; a `Secret`, or anything
  of the operator's, in a container of its own from a commit the operator
  approved, or on their machine (`parts.py`).
"""
