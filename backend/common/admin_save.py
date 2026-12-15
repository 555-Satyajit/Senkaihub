"""Admin saves that write only what the form changed.

ModelAdmin's default save writes every loaded column, readonly ones included, so a form opened
before a service update (Apex status, trust level, signal resolution) would silently undo it.
"""


def save_changed_fields(obj, form, change: bool) -> None:
    """Create normally; on change, save only the concrete fields the form changed."""
    if not change:
        obj.save()
        return
    concrete = {f.name for f in obj._meta.concrete_fields if not f.primary_key}
    fields = [name for name in form.changed_data if name in concrete]
    if not fields:
        return
    auto_now = [f.name for f in obj._meta.concrete_fields if getattr(f, "auto_now", False)]
    obj.save(update_fields=[*fields, *auto_now])
