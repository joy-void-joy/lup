"""Publishing: what's about to leave under the operator's name, told to every part hearing it before it leaves, which may refuse it.

`Publishing` is an event the part about to publish fires with `lup.heeded`:
`remote` before each push, `github` before each post. Every part of the
project hearing it is told, wherever it runs, and a method hearing it refuses
by raising `RefusedError` with the words the agent reads instead, and then
nothing leaves:

>>> import asyncio
>>> import lup
>>> from lup.core.publishing.events import Post, Publishing, Written
>>> class Guard(lup.Part):
...     '''Refuses what names the operator's host.'''
...
...     @lup.on(Publishing)
...     async def heard(self, publishing: Publishing) -> None:
...         '''Refuse a post naming the host, saying where.'''
...         if isinstance(publishing.published, Post):
...             for part in publishing.published.parts:
...                 if "myhost" in part.text:
...                     raise lup.RefusedError(f"the post's {part.name} names the host")
>>> post = Post(what="a comment on #12", parts=[Written(name="body", text="ran on myhost")])
>>> try:
...     asyncio.run(Guard().heard(Publishing(published=post)))
... except lup.RefusedError as refused:
...     print(refused)
the post's body names the host

Its decisions:
- **What would leave is told as text** (`events.py`): a push's ref and each
  commit the remote lacks, one commit an event, so a first push of a long
  history isn't one message; a post's parts. So a part hearing it reads
  nothing of the repository's, and runs wherever what it holds puts it.
- **A refusal says where it found what it refuses, by its kind, never the
  value itself:** a part hearing it knows what's private, and the agent
  reading the refusal needn't.
- **A method hearing it that fails lets nothing leave either:** what it
  raises goes up through the push or the post, since a check that didn't run
  let nothing through.
"""
