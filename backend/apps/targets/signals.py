from django.dispatch import Signal

# Sent with `target` and `actor`, inside the transaction, when a target must no longer be scanned.
# The scans module cancels its scans; this module does not know about scans.
approval_ended = Signal()
