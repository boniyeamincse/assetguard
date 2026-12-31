import hashlib
import io
import tempfile
import zipfile
from pathlib import Path

from django.test import SimpleTestCase

from scanner.tools.versions import VERSIONS, tool_path
from scripts.install_tools import install, main


class InstallToolsTests(SimpleTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source, self.folder = Path(folder.name, 'tool_1.0_amd64.zip'), Path(folder.name, 'tools')
        self.folder.mkdir()
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w') as archive:
            archive.writestr('tool', b'program')
            archive.writestr('../outside', b'x')
        self.source.write_bytes(data.getvalue())
        self.tool = {
            'version': '1.0',
            'url': f'file://{folder.name}/tool_{{version}}_{{arch}}.zip',
            'sha256': {'amd64': hashlib.sha256(data.getvalue()).hexdigest()},
        }

    def test_only_the_program_is_installed_and_only_once(self):
        path = install('tool', self.tool, self.folder, 'amd64')
        self.assertEqual((path.name, path.read_bytes(), path.stat().st_mode & 0o777), ('tool-1.0', b'program', 0o755))
        self.assertEqual(list(self.folder.iterdir()), [path])
        self.assertFalse(self.source.with_name('outside').exists())
        self.assertIsNone(install('tool', self.tool, self.folder, 'amd64'))

    def test_a_changed_file_is_refused(self):
        self.source.write_bytes(self.source.read_bytes() + b'x')
        with self.assertRaisesMessage(ValueError, 'checksum is wrong'):
            install('tool', self.tool, self.folder, 'amd64')
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_an_unknown_name_installs_nothing(self):
        with self.assertRaisesMessage(SystemExit, 'Unknown: nmap'):
            main(['naabu', 'nmap'])

    def test_every_tool_is_pinned(self):
        for name, tool in VERSIONS.items():
            with self.subTest(name):
                self.assertTrue(tool['url'].startswith(f'https://github.com/projectdiscovery/{name}/'))
                self.assertEqual(set(tool['sha256']), {'amd64', 'arm64'})
                self.assertTrue(all(len(value) == 64 for value in tool['sha256'].values()))
                self.assertEqual(tool_path(name).name, f'{name}-{tool["version"]}')
