"""Download the scanning tools listed in scanner/tools/versions.toml. Used by `make tools`.

Name tools to install only those: `python scripts/install_tools.py naabu`.

Nothing is installed unless its SHA-256 matches. Tools that are already there are skipped.
"""

import hashlib
import io
import os
import platform
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path
from urllib.request import urlopen

BACKEND = Path(__file__).resolve().parent.parent
VERSIONS = BACKEND / 'scanner' / 'tools' / 'versions.toml'
ARCHITECTURES = {'x86_64': 'amd64', 'aarch64': 'arm64'}
MAX_BYTES = 200 * 1024 * 1024


def install(name, tool, folder, arch):
    """Returns the installed file, or None if it was there already."""
    target = Path(folder) / f'{name}-{tool["version"]}'
    if target.exists():
        return None
    with urlopen(tool['url'].format(version=tool['version'], arch=arch), timeout=60) as response:  # noqa: S310 - fixed addresses; the checksum decides
        data = response.read(MAX_BYTES + 1)
    found = hashlib.sha256(data).hexdigest()
    if found != tool['sha256'][arch]:
        raise ValueError(f'{name}: the checksum is wrong. Expected {tool["sha256"][arch]}, got {found}.')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if archive.getinfo(name).file_size > MAX_BYTES:
            raise ValueError(f'{name}: the program is too large.')
        program = archive.read(name)
    # Under its final name only when complete, so that an interrupted download is not taken for a tool.
    handle, temporary = tempfile.mkstemp(dir=folder)
    with os.fdopen(handle, 'wb') as file:
        file.write(program)
    os.chmod(temporary, 0o755)  # noqa: S103 - a program that everyone may run
    os.replace(temporary, target)
    return target


def main(names):
    tools = tomllib.loads(VERSIONS.read_text(encoding='utf-8'))
    if unknown := set(names) - set(tools):
        sys.exit(f'Unknown: {", ".join(sorted(unknown))}. Known: {", ".join(tools)}.')
    arch = ARCHITECTURES.get(platform.machine())
    if sys.platform != 'linux' or arch is None:
        sys.exit('The scanning tools are available for Linux on x86_64 and arm64.')
    folder = Path(os.environ.get('SCANNER_TOOLS_DIR') or BACKEND / '.tools')
    folder.mkdir(parents=True, exist_ok=True)
    for name in names or tools:
        done = install(name, tools[name], folder, arch)
        print(f'{name} {tools[name]["version"]}: {"installed" if done else "already there"}')


if __name__ == '__main__':
    main(sys.argv[1:])
