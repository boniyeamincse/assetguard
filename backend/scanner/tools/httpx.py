import re
from dataclasses import dataclass

from .adapter import read_object
from .endpoints import read_endpoint

TIMEOUT = 5  # seconds
SERVER = re.compile(r'([^/(]+)(?:/([\w.+-]+))?')


@dataclass(frozen=True)
class WebSeen:
    address: str
    port: int
    scheme: str
    title: str
    product: str
    version: str
    technologies: tuple[str, ...]


class Httpx:
    """Asks each endpoint for its first page, once with HTTPS and, if that fails, with HTTP. Follows no redirects.

    The targets are IP addresses with a port. Option ``name``: the website to ask for. It is not looked up again, so
    only the address that was checked is contacted.
    """

    name = 'httpx'

    def build_command(self, inputs, limits):
        speed = str(limits.requests_per_second)
        website = inputs.options.get('name')
        return [
            *('-json', '-silent', '-disable-update-check', '-omit-body', '-cdn=false'),
            *('-title', '-web-server', '-tech-detect'),
            *('-random-agent=false', '-header', 'User-Agent: AssetGuard'),
            *(('-header', f'Host: {website}', '-sni-name', website) if website else ()),
            *('-rate-limit', speed, '-threads', speed, '-timeout', str(TIMEOUT), '-retries', '0'),
        ]

    def parse_line(self, line):
        found = read_object(line, input=str, scheme=str)
        if found['scheme'] not in ('http', 'https'):
            raise ValueError('not a website')
        technologies = found.get('tech') or []
        if not isinstance(technologies, list) or not all(isinstance(item, str) for item in technologies):
            raise ValueError('tech has the wrong type')
        server = SERVER.match(str(found.get('webserver') or ''))
        product, version = server.groups('') if server else ('', '')
        address, port = read_endpoint(found['input'])
        title = str(found.get('title') or '')
        return WebSeen(address, port, found['scheme'], title, product.strip(), version, tuple(technologies))

    def is_success(self, exit_code, stderr):
        return exit_code == 0
