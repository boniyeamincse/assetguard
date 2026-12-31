"""The exact tools AssetGuard uses, from ``versions.toml``."""

import tomllib
from pathlib import Path

from django.conf import settings

VERSIONS = tomllib.loads(Path(__file__).with_name('versions.toml').read_text(encoding='utf-8'))


def tool_path(name):
    """The version is part of the file name, so an old file is never used after an update."""
    return Path(settings.SCANNER_TOOLS_DIR) / f'{name}-{VERSIONS[name]["version"]}'
