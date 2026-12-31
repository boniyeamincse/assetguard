import tempfile
from pathlib import Path

from django.test import SimpleTestCase

from scripts.check_docs import SECTIONS, check


class CheckDocsTests(SimpleTestCase):
    def problems(self, files):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name, text in files.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text, encoding='utf-8')
            return check(root)[1]

    def test_good_links_pass(self):
        text = '# A b\n[x](docs/b.md#c-d) [y](#a-b) [z](https://example.com/none)\n'
        self.assertEqual(self.problems({'a.md': text, 'docs/b.md': '## C d\n'}), [])

    def test_missing_file_and_heading_are_found(self):
        self.assertEqual(len(self.problems({'a.md': '[x](none.md) [y](b.md#none)', 'b.md': '# B\n'})), 2)

    def test_module_page_needs_every_section(self):
        page = '\n'.join(f'## {section}' for section in SECTIONS[:-1])
        problems = self.problems({'docs/modules/x.md': page, 'docs/modules/README.md': '# M\n'})
        self.assertEqual(len(problems), 1)
        self.assertIn('Progress', problems[0])
