from dataclasses import dataclass

from .adapter import read_object


@dataclass(frozen=True)
class NameSeen:
    name: str
    addresses: tuple[str, ...]


class Dnsx:
    """Looks up many names. The targets are names.

    Option ``resolvers``: the DNS servers to ask. Without it dnsx would ask public ones, and tell them the names.
    """

    name = 'dnsx'

    def build_command(self, inputs, limits):
        speed = str(limits.requests_per_second)
        return [
            *('-json', '-silent', '-disable-update-check', '-omit-raw', '-a', '-aaaa'),
            *('-resolver', ','.join(inputs.options['resolvers'])),
            *('-rate-limit', speed, '-threads', speed, '-retry', '2'),
        ]

    def parse_line(self, line):
        found = read_object(line, host=str)
        addresses = [*(found.get('a') or []), *(found.get('aaaa') or [])]
        if not all(isinstance(address, str) for address in addresses):
            raise ValueError('an address has the wrong type')
        return NameSeen(found['host'].lower(), tuple(addresses)) if addresses else None

    def is_success(self, exit_code, stderr):
        return exit_code == 0
