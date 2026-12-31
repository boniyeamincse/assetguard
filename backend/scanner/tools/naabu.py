from dataclasses import dataclass

from .adapter import read_object

ATTEMPTS = 2  # connections to a port that does not answer
TIMEOUT = 1000  # milliseconds


@dataclass(frozen=True)
class PortSeen:
    address: str
    port: int
    is_open: bool


class Naabu:
    """Finds open TCP ports with ordinary connections, which need no special rights.

    Options: ``ports``, such as "22,80-90". The targets must be IP addresses, so that Naabu looks up nothing.
    """

    name = 'naabu'

    def build_command(self, inputs, limits):
        speed = limits.requests_per_second
        return [
            *('-scan-type', 'c', '-skip-host-discovery'),
            *('-port', inputs.options['ports']),
            *('-rate', str(speed), '-c', str(speed), '-retries', str(ATTEMPTS), '-timeout', str(TIMEOUT)),
            *('-warm-up-time', '0', '-port-state', '-json', '-silent', '-disable-update-check'),
        ]

    def parse_line(self, line):
        found = read_object(line, ip=str, port=int, protocol=str)
        state = found.get('state', 'open')
        if not 1 <= found['port'] <= 65535 or found['protocol'] != 'tcp' or state not in ('open', 'closed'):
            raise ValueError('not a port')
        return PortSeen(found['ip'], found['port'], state == 'open')

    def is_success(self, exit_code, stderr):
        return exit_code == 0
