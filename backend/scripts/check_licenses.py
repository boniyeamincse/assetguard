"""Refuse installed Python packages whose license the project does not accept.

The rules are explained in docs/legal/licensing-policy.md. Run this in an
environment that holds only the project's requirements.
"""

import re
import sys
from importlib.metadata import distributions

ACCEPTED = {'0BSD', 'Apache-2.0', 'BSD-2-Clause', 'BSD-3-Clause', 'ISC', 'MIT', 'PostgreSQL', 'PSF-2.0'}

# Names used by packages that do not declare an SPDX expression yet.
ALIASES = {
    'BSD': 'BSD-3-Clause',
    'BSD License': 'BSD-3-Clause',
    'MIT License': 'MIT',
    'Apache Software License': 'Apache-2.0',
}

# Other licenses, each accepted for one package after a review recorded in the policy.
REVIEWED = {
    'pillow': 'MIT-CMU',
    'psycopg': 'LGPL-3.0-only',
    'psycopg-binary': 'LGPL-3.0-only',
    'psycopg-pool': 'LGPL-3.0-only',
}


def license_of(package):
    """The declared license as an SPDX expression, or the raw text if it is not one."""
    metadata = package.metadata
    if metadata.get('License-Expression'):
        return metadata['License-Expression']
    names = [
        classifier.split(' :: ')[-1]
        for classifier in metadata.get_all('Classifier') or []
        if classifier.startswith('License :: ') and classifier != 'License :: OSI Approved'
    ]
    names = names or [(metadata.get('License') or 'unknown').strip().split('\n')[0]]
    return ' AND '.join(ALIASES.get(name, name) for name in names)


def is_accepted(expression, accepted):
    """Every part of an AND must be accepted, and at least one part of an OR."""
    tokens = re.findall(r'[()]|[^\s()]+', expression)

    def either():
        result = both()
        while tokens[:1] == ['OR']:
            tokens.pop(0)
            result = both() or result
        return result

    def both():
        result = single()
        while tokens[:1] == ['AND']:
            tokens.pop(0)
            result = single() and result
        return result

    def single():
        word = tokens.pop(0) if tokens else ''
        if word != '(':
            return word in accepted
        result = either()
        return tokens[:1] == [')'] and bool(tokens.pop(0)) and result

    result = either()
    return result and not tokens  # anything left over was not understood


def problem(package):
    expression = license_of(package)
    accepted = ACCEPTED | {REVIEWED.get(package.name.lower(), 'MIT')}
    if is_accepted(expression, accepted):
        return None
    return f'{package.name}: license not accepted: {expression}'


if __name__ == '__main__':
    packages = list(distributions())
    problems = sorted(filter(None, map(problem, packages)))
    print('\n'.join(problems) or f'{len(packages)} packages checked, all licenses accepted')
    sys.exit(bool(problems))
