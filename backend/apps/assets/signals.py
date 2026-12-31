from django.dispatch import Signal

# Sent with `source` and `target`, inside the transaction, so that other modules move their records to the target.
assets_merged = Signal()
