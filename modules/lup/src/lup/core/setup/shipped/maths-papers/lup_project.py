"""The project's declaration: lup's default modules, and `papers`, its own."""

from lup import Modules, Project
from papers import Papers

project = Project(modules=Modules.default().add(Papers()))
