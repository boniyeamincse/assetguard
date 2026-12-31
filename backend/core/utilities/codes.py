from django.utils import timezone


def next_yearly_code(model, field, prefix):
    """Return the next code in a per-year sequence, such as ``AST-2026-0001``."""
    stem = f'{prefix}-{timezone.now().year}'
    last = (
        model.objects.filter(**{f'{field}__startswith': stem})
        .order_by(f'-{field}')
        .values_list(field, flat=True)
        .first()
    )
    number = int(last.split('-')[-1]) + 1 if last else 1
    return f'{stem}-{number:04d}'
