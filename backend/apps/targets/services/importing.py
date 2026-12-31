"""Adding many targets from a CSV file: all of them, or none when a line is wrong."""

import csv
import io

from django.core.exceptions import NON_FIELD_ERRORS, ValidationError
from django.db import transaction

from apps.targets.models import Target
from core.permissions import require

from .targets import create_target

MAX_ROWS = 1000
MAX_BYTES = 1024 * 1024
REQUIRED = ('address', 'reason')
SWITCHES = ('include_subdomains', 'include_resolved_ips')
SPEED = 'max_requests_per_second'
COLUMNS = (*REQUIRED, *SWITCHES, SPEED)
YES_NO = {'yes': True, 'true': True, '1': True, 'no': False, 'false': False, '0': False, '': False}


class ImportFailed(Exception):
    """Nothing was saved. ``errors`` has one text for each problem, with its line number."""

    def __init__(self, errors):
        super().__init__(f'{len(errors)} problems')
        self.errors = errors


def _reader(data):
    if len(data) > MAX_BYTES:
        raise ImportFailed(['The file is larger than 1 MB.'])
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError as error:
        raise ImportFailed(['The file is not UTF-8 text. Save it as "CSV UTF-8".']) from error
    if '\0' in text:
        raise ImportFailed(['The file is not a text file.'])
    reader = csv.DictReader(io.StringIO(text, newline=''), strict=True)
    reader.fieldnames = [name.strip().lower() for name in reader.fieldnames or ()]
    names = reader.fieldnames
    problems = [f'Line 1: the column "{name}" is missing.' for name in REQUIRED if name not in names]
    problems += [f'Line 1: unknown column "{name}".' for name in names if name not in COLUMNS]
    if len(set(names)) != len(names):
        problems.append('Line 1: a column appears twice.')
    if problems:
        raise ImportFailed(problems)
    return reader


def _details(row):
    if None in row or None in row.values():
        raise ValidationError('The number of values differs from the number of columns.')
    row = {name: value.strip() for name, value in row.items()}
    details = {'address': row['address'], 'permission_note': row['reason']}
    if not row['address']:
        raise ValidationError('The address is empty.')
    for name in SWITCHES:
        answer = row.get(name, '').lower()
        if answer not in YES_NO:
            raise ValidationError(f'Write yes or no in "{name}".')
        details[name] = YES_NO[answer]
    if row.get(SPEED):
        if not (row[SPEED].isascii() and row[SPEED].isdecimal() and len(row[SPEED]) < 6):
            raise ValidationError(f'Write a whole number in "{SPEED}".')
        details[SPEED] = int(row[SPEED])
    return details


def _messages(error):
    if not hasattr(error, 'error_dict'):
        return error.messages
    texts = []
    for name, messages in error.message_dict.items():
        prefix = '' if name == NON_FIELD_ERRORS else f'{Target._meta.get_field(name).verbose_name}: '
        texts += [prefix + message for message in messages]
    return texts


@transaction.atomic
def import_targets(*, actor, data):
    """Add the targets in this CSV file (bytes). Raises ImportFailed, with every problem, and then saves nothing."""
    require(actor, 'targets.add')
    reader, targets, errors = _reader(data), [], []
    try:
        for row in reader:
            if len(targets) + len(errors) >= MAX_ROWS:
                raise ImportFailed([f'The file has more than {MAX_ROWS} targets. Split it.'])
            try:
                targets.append(create_target(actor=actor, **_details(row)))
            except ValidationError as error:
                errors += [f'Line {reader.line_num}: {message}' for message in _messages(error)]
    except csv.Error as error:
        errors.append(f'Line {reader.line_num}: the quotes or commas are wrong ({error}).')
    if errors:
        raise ImportFailed(errors)
    if not targets:
        raise ImportFailed(['The file has no targets.'])
    return targets
