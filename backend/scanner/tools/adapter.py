import json
from dataclasses import dataclass, field
from typing import Any, Protocol

MB = 1024 * 1024


@dataclass(frozen=True)
class Limits:
    seconds: float = 600
    output_bytes: int = 100 * MB
    line_bytes: int = MB
    memory_bytes: int = 1024 * MB
    file_bytes: int = 100 * MB
    requests_per_second: int = 10


@dataclass(frozen=True)
class StageInput:
    """What a tool works on. The runner gives it the targets on standard input, one on each line."""

    targets: tuple[str, ...]
    options: dict[str, Any] = field(default_factory=dict)


class ToolAdapter(Protocol):
    name: str

    def build_command(self, inputs: StageInput, limits: Limits) -> list[str]:
        """The arguments after the program name. Never put a target here."""

    def parse_line(self, line: str) -> Any | None:
        """One observation, or None for a line without one. Raises ValueError for a line it does not understand."""

    def is_success(self, exit_code: int, stderr: str) -> bool: ...


def read_object(line, **types):
    """The JSON object on this line, after checking the type of each named field. Raises ValueError."""
    try:
        found = json.loads(line)
    except RecursionError as error:
        raise ValueError('too deeply nested') from error
    if not isinstance(found, dict):
        raise ValueError('not an object')
    for name, expected in types.items():
        value = found.get(name)
        if not isinstance(value, expected) or (isinstance(value, bool) and expected is not bool):
            raise ValueError(f'{name} is missing or has the wrong type')
    return found
