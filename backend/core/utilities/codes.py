from django.db import transaction
from django.db.models import BigIntegerField, Max
from django.db.models.functions import Cast, Substr
from django.utils import timezone

from core.models import YearlyCounter


@transaction.atomic
def next_yearly_code(model, field, prefix):
    """Reserve the next code, initializing from pre-upgrade rows on first use."""
    stem = f'{prefix}-{timezone.now().year}'

    def existing_max():
        matching = model.objects.filter(**{f'{field}__regex': rf'^{stem}-[0-9]+$'})
        suffix = Cast(Substr(field, len(stem) + 2), BigIntegerField())
        return matching.aggregate(number=Max(suffix, default=0))['number']

    # The primary key resolves simultaneous first inserts. get_or_create
    # re-reads the winning row under the same lock if another insert wins.
    counter, _ = YearlyCounter.objects.select_for_update().get_or_create(
        stem=stem, defaults={'last_number': existing_max}
    )
    counter.last_number += 1
    counter.save(update_fields=['last_number'])
    return f'{stem}-{counter.last_number:04d}'
