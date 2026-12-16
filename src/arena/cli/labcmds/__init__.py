"""The `arena lab` commands, one module per lab area (T569; the areas of
`arena.lab.results.LAB_GROUPS`). Importing the package registers every command on `lab`."""

from arena.cli.labcmds import agents, classical, evaluation, models, serving

__all__ = ["agents", "classical", "evaluation", "models", "serving"]
