"""Runtime settings access: flip a boolean on Toggles by its dotted path."""
def toggle_setting(path):
    from meltygui.core.runtime.toggles import Toggles
    owner = Toggles
    parts = path.split('.')
    for part in parts[:-1]:
        owner = getattr(owner, part)
    value = not getattr(owner, parts[-1])
    setattr(owner, parts[-1], value)
    return value
