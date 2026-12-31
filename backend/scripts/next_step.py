"""Show progress and the next step of docs/development/plan/README.md."""

import re
import sys
from pathlib import Path

PLAN = Path(__file__).resolve().parents[2] / 'docs/development/plan/README.md'
ROW = re.compile(r'^\| (\d+\.\d+[a-z]?) \| (.+?) \| (.+?) \| (.+?) \|$', re.M)
STATUSES = {'todo', 'doing', 'done', 'blocked'}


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


def main():
    try:
        steps = read_steps(PLAN.read_text(encoding='utf-8'))
    except ValueError as error:
        sys.exit(f'Plan error: {error}')
    done = sum(status == 'done' for _, _, status in steps.values())
    print(f'{done} of {len(steps)} steps done')
    for number, (title, _, status) in steps.items():
        if status == 'blocked':
            print(f'Blocked: {number} {title}')
    number = next_step(steps)
    if number is None:
        print('No step is ready.')
        return
    title, _, status = steps[number]
    name = 'phase-5-6.md' if number[0] in '56' else f'phase-{number[0]}.md'
    print(f'{"Continue" if status == "doing" else "Next"}: {number} {title}')
    print(f'Details: docs/development/plan/{name}')


if __name__ == '__main__':
    main()
