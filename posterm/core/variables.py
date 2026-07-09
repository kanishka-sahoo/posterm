"""{{variable}} resolution from environments and ${VAR} expansion from the shell.

Resolution runs in two passes over the text: first {{name}} lookups against the
merged environment variables, then ${NAME} against the shell environment — so an
environment value may itself contain ${NAME}. Any name that fails to resolve is
collected and reported in a single UnresolvedVariableError.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping

VAR_RE = re.compile(r"\{\{([A-Za-z0-9_]+)\}\}")
ENV_RE = re.compile(r"\$\{([A-Za-z0-9_]+)\}")


class UnresolvedVariableError(Exception):
    def __init__(self, names: list[str]) -> None:
        self.names = sorted(set(names))
        super().__init__("unresolved variables: " + ", ".join(self.names))


def merge_variables(env_values: dict, secret_values: dict) -> dict[str, str]:
    """Merge environment values with secrets; secrets win."""
    merged = {**env_values, **secret_values}
    return {str(k): str(v) for k, v in merged.items()}


def resolve(text: str, variables: dict[str, str], environ: Mapping[str, str] = os.environ) -> str:
    missing: list[str] = []

    def sub_var(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in variables:
            missing.append("{{" + name + "}}")
            return match.group(0)
        return variables[name]

    def sub_env(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in environ:
            missing.append("${" + name + "}")
            return match.group(0)
        return environ[name]

    result = ENV_RE.sub(sub_env, VAR_RE.sub(sub_var, text))
    if missing:
        raise UnresolvedVariableError(missing)
    return result
