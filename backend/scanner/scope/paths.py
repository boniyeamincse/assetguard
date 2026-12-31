"""Comparing web paths the careful way: a path is excluded if any common way to read it is excluded."""

import re
from posixpath import normpath
from urllib.parse import unquote

MAX_DECODING = 5


def _plain(path):
    without_parameters = re.sub(r';[^/]*', '', path).replace('\\', '/').casefold()
    return re.sub(r'/+', '/', f'/{without_parameters}')


def readings(path):
    """The path as different servers may read it, or None when it is encoded too often to tell."""
    found = set()
    for _ in range(MAX_DECODING):
        plain = _plain(path)
        found |= {plain, normpath(plain)}
        decoded = unquote(path)
        if decoded == path:
            return found
        path = decoded
    return None


def is_inside(path, excluded):
    base = normpath(_plain(unquote(re.split(r'[?#]', excluded)[0]))).rstrip('/')
    found = readings(path)
    return found is None or any(reading == base or reading.startswith(f'{base}/') for reading in found)
