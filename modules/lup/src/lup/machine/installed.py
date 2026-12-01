"""The declaration the machine's parts run from where no home repository is named: lup's default modules and `Hosting`, as the installed `lup` ships them.

Whoever only builds with lup never names a home repository: installing `lup` is
approving its code, so the machine's parts run from the installed package
itself (`lup/machine/README.md`, *The loader*), and they start sessions as the
home repository's would.
"""

from lup.core.declaration.module import Modules
from lup.core.declaration.project import Project
from lup.machine.module import Hosting

project = Project(modules=Modules.default().add(Hosting()))
