from dataclasses import dataclass
from datetime import datetime

from .adapter import read_object
from .endpoints import read_endpoint

TIMEOUT = 5  # seconds
THREADS = 5
MAX_NAMES = 100  # large hosting companies put hundreds of customers into one certificate


@dataclass(frozen=True)
class CertificateSeen:
    address: str
    port: int
    subject: str
    issuer: str
    names: tuple[str, ...]
    valid_from: datetime
    expires: datetime
    self_signed: bool
    tls_version: str

    def details(self):
        """Plain data to save with the service."""
        return {
            'subject': self.subject,
            'issuer': self.issuer,
            'names': list(self.names),
            'valid_from': self.valid_from.isoformat(),
            'expires': self.expires.isoformat(),
            'self_signed': self.self_signed,
            'tls_version': self.tls_version,
        }


class Tlsx:
    """Reads the certificate of each endpoint that speaks TLS.

    The targets are IP addresses with a port. Option ``name``: the hostname to ask for; it is not looked up.
    """

    name = 'tlsx'

    def build_command(self, inputs, limits):
        website = inputs.options.get('name')
        threads = min(THREADS, limits.requests_per_second)
        # There is no speed option: each thread waits after a connection.
        delay = 1000 * threads // limits.requests_per_second
        return [
            *('-json', '-silent', '-disable-update-check', '-scan-mode', 'ctls'),
            *(('-sni', website) if website else ()),
            *('-concurrency', str(threads), '-delay', f'{delay}ms', '-timeout', str(TIMEOUT), '-retry', '1'),
        ]

    def parse_line(self, line):
        found = read_object(line, host=str, port=str, not_before=str, not_after=str)
        names = found.get('subject_an') or []
        if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
            raise ValueError('subject_an has the wrong type')
        address, port = read_endpoint(f'{found["host"]}:{found["port"]}')
        return CertificateSeen(
            address,
            port,
            subject=str(found.get('subject_dn') or '')[:200],
            issuer=str(found.get('issuer_dn') or '')[:200],
            names=tuple(name[:253] for name in names[:MAX_NAMES]),
            valid_from=datetime.fromisoformat(found['not_before']),
            expires=datetime.fromisoformat(found['not_after']),
            self_signed=found.get('self_signed') is True,
            tls_version=str(found.get('tls_version') or '')[:10],
        )

    def is_success(self, exit_code, stderr):
        return exit_code == 0
