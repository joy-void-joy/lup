# The store

Where modules keep what must outlast a call: typed records, every version kept, in one SQLite database for every repository. It's the core's, every module's records are kinds it declares, and every module's code, a project's own included, keeps and reads them through one door, `lup.store`.

```python
import lup
from lup import Agent, Edge, Model, Module, Node, Part, Parts, Recorded


class Run(Node):
    """A session writing one paper."""

    kind: str = "papers:run"
    topic: str


class Submission(Node):
    """One version of a paper, as its run's agent submitted it."""

    kind: str = "papers:submission"
    source: str


class Of(Edge):
    """A submission, drawn to its run."""

    kind: str = "papers:of"


class Submitting(Model):
    """A version of a run's paper."""

    topic: str
    source: str


class Submitted(Model):
    """A version kept."""

    key: int


class Runs(Part, project=True):
    """Keeping each run's submissions: the project's own part, which the agent's `submit` tool, in their room, calls."""

    @lup.service
    async def submitted(self, submitting: Submitting, by: Agent) -> Submitted:
        """Keep a version of the run's paper, as its agent submitted it."""
        [run] = [each for each in await lup.store.nodes(Run) if each.topic == submitting.topic]
        kept = await lup.store.kept(
            Submission(source=submitting.source), by=by, drawn=[Of(target=run.key)]
        )
        return Submitted(key=kept.key)


class Papers(Module):
    """Writing papers."""

    name = "papers"
    parts: Parts = Parts.of(Runs)
    kinds: Recorded = Recorded.of(Run, Submission, Of)
```

## Records

- **A node** (`Node`) is something kept: every version of it, the latest being the node as it stands. It has a key, the store's own, which edges and other nodes name it by, and a name where its kind gives one, unique in its repository, which `@` takes beside parties' names. A node of a numbered kind (`numbered = True`) also has a number from one sequence for every repository, cited `@12`; other kinds don't take one, so a party made never moves the numbers the operator reads.
- **An edge** (`Edge`) joins two nodes, or says something of one: never changed once drawn, read in the order drawn. A later edge from the same node can take an earlier one's place where its kind says so (`Edge.replaces`), as moving a concern draws a later place rather than changing one. Its ends may be of different repositories, as a friction said in one project's session lands in another's pile.
- **Where a node stands is read from the edges drawn to it, never stored on it:** a status kept on a record outlives what justified it.
- **Each record says** its kind, the kinds its class derives from (`ancestry`), its repository, who wrote it (the key of a party's node, or none for lup itself, a module's code among it) and when. A time says when; what came after what is the store's own order, a key's and an edge's place, so two acts in one moment keep their order.
- **A kind** is a subclass whose `kind` field's default names it, namespaced by its module (`inbox:concern`). A record of a kind no loaded class declares reads as the nearest kind it derives from that one does, else the base class, every field it held kept, never refused or dropped: a project's kind of item reads as the inbox's `Item` wherever its class isn't loaded, and an earlier lup, or one without the module, reads it and writes it back whole. A read of a kind finds the records of every kind deriving from it, those no class declares among them, whose lineage the store keeps as they're first written.
- **A kind refuses what it can't be:** a node as it's kept (`Node.refused`), an edge, which alone sees both its ends, as it's drawn (`Edge.refused`).

A module lists its kinds in a `Recorded` field, a selection as `Parts` is. Resolving a declaration gathers every module's (`Resolved.kinds`), and a kind two modules declare fails the load, naming both, rather than one reading the other's records as its own.

## The door

`lup.store` is how a module's code keeps and reads its records, wherever it runs: `kept` (a node, or a version of one, with the edges `drawn` from it, in one transaction), `drawn`, `found`, `named`, `nodes`, `versions`, `drawn_to` and `drawn_from`, named as the database's. Each is a call of the core's part `Store`, carried to the store's process, and answers the records as the caller's own classes: the class asked for, or the one deriving from it that declares the record's kind.

**Who may write what:**
- **A project's own code** (`Codebase`) keeps and reads its own repository's records alone: another's node reads as none, and an edge to it, or naming another repository, is refused. The machine's own parts name the repository they keep or read.
- **An agent reaches the store through a module's code,** never from their room: a part in a session's room, the worktree's code, is refused, and a service of the project's own part (`project=True`), running in the project's container from the commit the operator approved, keeps what the agent's call says, so code an agent wrote and nobody approved writes no record.
- **The store says each record's repository, writer and time,** from who lup says calls, whatever the record holds: the writer is an agent of the project the module's code names (`by=`), whose call it answers, or nobody, for the module's own record, and never the operator. A record by the operator is one lup saw come from them, through a module's part holding the database: the inbox's commands.
- **The door keeps no kind of a module keeping its records on the database directly,** nor one deriving from one: the inbox's parties, concerns and items, and the operator's acts on them, are the inbox's alone. A module's own kind of item goes through the inbox's `post` (`lup/inbox/README.md`).

**A project's kinds run where the project's code runs.** The store runs only the home repository's approved code, so it keeps a project module's records as the nearest kind it has a class for, every field kept, checking what it can of any record: its repository, versions in order, a name unique, both ends of an edge there. A kind's own rules run on the caller's side: `Node.refused` before the node is sent, run again over each node it asks for until it asks for nothing new; `Edge.refused` over both ends, read first; `Edge.replaces` over the later edges the store sends back for `current`.

## The database

`Database` is one SQLite file, or one kept nowhere (`":memory:"`):
- **Every version kept.** `kept` adds a node, giving it its key and, for a numbered kind, its number, or appends a version of one, never older than the one it follows; `versions` reads them all.
- **Indexed, so no read walks it:** a node's latest version is one row, found by its key, its number, its repository and kind, or its name; an edge by the node it's drawn to or from, or by its kind.
- **One connection, behind one lock:** a write is one transaction, `writing` holds one across several so they're kept together or not at all, each inside it a savepoint, and `together` holds the lock across several reads, so they see one state.
- **Synced at checkpoints:** in write-ahead mode with `synchronous = NORMAL`, a transaction can be lost to a power cut, never to the program's crash.
- **Plain records** beside the graph: what's rewritten in place by its name, with no version and no key, as a draft changing at every pause in typing.
- **Its tables' version** is kept in the database: an earlier one is brought up to date as it opens, and a later one is refused. A table added that an earlier lup doesn't read, as the kinds' lineage, is made as it opens without a version of its own, so that lup still opens it.

**Who holds it.** A part's field typed `Database` is the store's database itself: lup opens it once, in the store's own directory under the machine's data (`layout.py`), its records read as every module declares them, and every part holding it runs in one process, the store's, one for the machine, from approved code, sharing it and what it remembers reading. The core's `Store`, serving the door, holds it, and so does the inbox's part, whose reads and acts, hundreds of reads for a view and several records in one transaction for an act, go to it directly.
