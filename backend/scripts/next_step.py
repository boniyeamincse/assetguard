"""Show where development is, using TASKS.md, AI_LOG.md and the step details.

Usage: next_step.py            show the next step, its details and the last log entry
       next_step.py --update   rewrite the summary at the top of TASKS.md
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TASKS = ROOT / 'TASKS.md'
LOG = ROOT / 'AI_LOG.md'
PLAN = ROOT / 'docs/development/plan'

ROW = re.compile(r'^\| (\d+\.\d+[a-z]?) \| (.+?) \| (.+?) \| (.+?) \|$', re.M)
PHASE = re.compile(r'^## Phase (\d+): (.+)$', re.M)
SUMMARY = re.compile(r'(<!-- progress:start -->\n).*?(<!-- progress:end -->)', re.S)
ENTRY = re.compile(r'^## \d{4}-\d{2}-\d{2} \|.*?(?=^## |\Z)', re.M | re.S)
STATUSES = {'todo', 'doing', 'done', 'blocked'}
MAX_ENTRIES = 10
MAX_WORDS = 150


def read_steps(text):
    steps = {}
    for number, title, needs, status in ROW.findall(text):
        if number in steps:
            raise ValueError(f'step {number} is listed twice')
        if status not in STATUSES:
            raise ValueError(f'step {number} has unknown status "{status}"')
        steps[number] = (title, [] if needs == '-' else needs.split(', '), status)
    if not steps:
        raise ValueError('no steps found')
    for number, (_, needs, status) in steps.items():
        for need in needs:
            if need not in steps:
                raise ValueError(f'step {number} needs unknown step {need}')
            if status in ('doing', 'done') and steps[need][2] != 'done':
                raise ValueError(f'step {number} is {status}, but {need} is not done')
    if sum(status == 'doing' for _, _, status in steps.values()) > 1:
        raise ValueError('more than one step is doing')
    return steps


def next_step(steps):
    """A step in progress first, otherwise the first one that is ready."""
    for number, (_, _, status) in steps.items():
        if status == 'doing':
            return number
    for number, (_, needs, status) in steps.items():
        if status == 'todo' and all(steps[need][2] == 'done' for need in needs):
            return number
    return None


def summary(text):
    steps = read_steps(text)
    number = next_step(steps)
    if number is None:
        now = 'No step is ready'
    else:
        title, _, status = steps[number]
        now = f'{"Building" if status == "doing" else "Next"}: {number} {title}'
    done = [number for number, step in steps.items() if step[2] == 'done']
    lines = [f'**{now}**', '', f'{len(done)} of {len(steps)} steps done.', '', '| Phase | Done |', '|---|---|']
    for phase, name in PHASE.findall(text):
        numbers = [number for number in steps if number.split('.')[0] == phase]
        lines.append(f'| {phase}. {name} | {sum(number in done for number in numbers)} of {len(numbers)} |')
    blocked = [f'{number} {step[0]}' for number, step in steps.items() if step[2] == 'blocked']
    if blocked:
        lines += ['', f'Blocked: {", ".join(blocked)}']
    return '\n'.join(lines) + '\n'


def with_summary(text):
    if not SUMMARY.search(text):
        raise ValueError('the progress markers are missing')
    return SUMMARY.sub(lambda match: match[1] + summary(text) + match[2], text)


def details(number, folder=PLAN):
    """Only the part of the plan about one step."""
    for path in sorted(folder.glob('phase-*.md')):
        text = path.read_text(encoding='utf-8')
        found = re.search(rf'^## {re.escape(number)} .*?(?=^## |^\*\*Phase done|\Z)', text, re.M | re.S)
        found = found or re.search(rf'^\| {re.escape(number)} .*$', text, re.M)
        if found:
            return f'{found[0].strip()}\n\nFrom: {path.relative_to(folder.parents[2])}'
    raise ValueError(f'step {number} has no details')


def read_log(text):
    entries = [entry.strip() for entry in ENTRY.findall(text)]
    if not entries:
        raise ValueError('AI_LOG.md has no entries')
    if len(entries) > MAX_ENTRIES:
        raise ValueError(f'AI_LOG.md has more than {MAX_ENTRIES} entries; move old ones to docs/archive/ai-log.md')
    for entry in entries:
        if len(entry.split()) > MAX_WORDS:
            raise ValueError(f'log entry is longer than {MAX_WORDS} words: {entry.splitlines()[0]}')
    return entries


def main():
    text = TASKS.read_text(encoding='utf-8')
    updated = with_summary(text)
    if '--update' in sys.argv:
        TASKS.write_text(updated, encoding='utf-8')
        print('TASKS.md summary updated')
        return
    print(summary(text))
    number = next_step(read_steps(text))
    if number:
        print(f'--- Step details ---\n{details(number)}\n')
    print(f'--- Last log entry ---\n{read_log(LOG.read_text(encoding="utf-8"))[0]}')


if __name__ == '__main__':
    try:
        main()
    except ValueError as error:
        sys.exit(f'Plan error: {error}')
