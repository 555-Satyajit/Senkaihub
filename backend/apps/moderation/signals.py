"""Django signals other apps hook into (reporter accuracy, strikes) without editing moderation."""

from django.dispatch import Signal

# Sent once per resolution, inside the resolving transaction, with the kwarg `integrity_signal`
# (the IntegritySignal). Django's send() already uses `signal` for the Signal itself.
integrity_signal_resolved = Signal()
