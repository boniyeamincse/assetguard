"""Find broken links in Markdown files and missing sections in module pages."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SECTIONS = ['In short', 'Who uses it', 'Example', 'Information it keeps', 'Pages', 'Rules', 'Works with', 'Progress']


def without_code(text):
    return re.sub(r'^```.*?^```', '', text, flags=re.M | re.S)


def anchors(text):
    headings = re.findall(r'^#+ (.+)$', without_code(text), re.M)
    return {re.sub(r'[^\w\- ]', '', heading.lower()).strip().replace(' ', '-') for heading in headings}


def broken_links(path):
    for link in re.findall(r'\]\(([^)\s]+)\)', without_code(path.read_text(encoding='utf-8'))):
        if re.match(r'[a-z]+:', link):
            continue
        name, _, anchor = link.partition('#')
        target = path.parent / name if name else path
        if not target.exists():
            yield f'{path}: file not found: {link}'
        elif anchor and target.suffix == '.md' and anchor not in anchors(target.read_text(encoding='utf-8')):
            yield f'{path}: heading not found: {link}'


def missing_sections(path):
    found = re.findall(r'^## (.+)$', path.read_text(encoding='utf-8'), re.M)
    return [f'{path}: missing section: {section}' for section in SECTIONS if section not in found]


def check(root):
    files = [*root.glob('*.md'), *root.glob('docs/**/*.md'), *root.glob('.agents/**/*.md')]
    problems = [problem for path in files for problem in broken_links(path)]
    for path in root.glob('docs/modules/*.md'):
        if path.name != 'README.md':
            problems += missing_sections(path)
    return files, problems


if __name__ == '__main__':
    files, problems = check(ROOT)
    print('\n'.join(problems) or f'{len(files)} documents checked, no problems')
    sys.exit(bool(problems))
