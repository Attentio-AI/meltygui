"""Keep a published calculation editable only through the path that supplied it."""
from meltygui.model.source_binding_model import _slot


class Selection:
    def __init__(self, sites, request):
        self.sites, self.request = sites, request
        self.clear()

    def clear(self):
        self.current = self.press = self.held = None
        self.blocked = False
        self.visible, self.values, self.choices = {}, {}, {}
        self.rendered = None
        self.pending = []

    def gesture(self, press):
        if self.press is not press:
            self.press = press
            self.held = self.visible.copy() if press is not None else None
            if press is not None and self.current is not None:
                # Custom inspectors can write the root directly without rendering its fields.
                for key in self.current:
                    self.held[(), key] = self.current, self.current._destination(key)
            if self.blocked:
                self.blocked = False
                return self.current

    def bind(self, fields):
        """Publish once the producer has verified uniqueness, then resolve proposed writes."""
        fields._dependencies.selection = self
        if fields._stack is not None:
            fields._stack._project(fields, getattr, '_stack')
        self.current = fields
        self.values.clear()
        pending, self.pending = self.pending, []
        for write, arguments in pending:
            try:
                write(*arguments)
            except (AttributeError, LookupError, ValueError):
                # Removal or replacement cancels this sample. Never fall back to another input.
                continue

    def live(self, fields):
        return self.current is not None and fields._dependencies is self.current._dependencies

    def allows(self, fields, key):
        if not self.live(fields):
            return False
        # A cached editor can still show the previous result when a press arrives.
        if self.rendered is not self.current:
            self.visible.clear()
            self.rendered = self.current
        slot = fields._route, key
        address = fields._destination(key)
        # Retain the owner while its identity is in use, even if a container drops it.
        self.visible[slot] = fields, address
        if self.held is not None and (slot not in self.held or self.held[slot][1] != address):
            self.blocked = True
            return False
        return True

    def wrote(self, fields, key):
        # Only the writer can advance an immutable value during this gesture.
        slot = fields._route, key
        self.visible[slot] = fields, fields._destination(key)
        if self.held is not None:
            self.held[slot] = self.visible[slot]

    def defer(self, write, *arguments):
        if self.request and self.request():
            self.pending.append((write, arguments))
            return True
        return False

    @staticmethod
    def label(inputs, through):
        slot = _slot(through, strict=True)
        names = [name for name, field in inputs.items() if _slot(field, strict=True) == slot]
        return names[0] if len(names) == 1 else None

    def choice(self, row, inputs, selected, *, picked=False):
        if not picked and row in self.choices:
            selected = self.label(inputs, self.choices[row]) or selected
        if selected in inputs:
            self.choices[row] = inputs[selected]
            return selected
        self.choices.pop(row, None)
        return 'Auto'

    def resolve(self, held, key, through=None, *, reading=False):
        """Follow only the selected row. Its name alone cannot authorize an edit."""
        if self.current is None or not all(site.agrees() for site in self.sites):
            raise ValueError('The selected drawing changed')
        if self.live(held):
            return held, through
        current = self.current
        try:
            for step, name in held._route:
                current = step(current, name)
            if not self.live(current):
                raise ValueError('The selected row changed')
            if reading and _slot(current._fields[key]) == _slot(held._fields[key]):
                return current, None
            if current._destination(key) != held._destination(key):
                raise ValueError('The selected input changed')
            if through is not None:
                inputs = current._inputs(key)
                label = self.label(inputs, through)
                if label is None or not any(item is through for item in held._inputs(key).values()):
                    raise ValueError('The selected input changed')
                through = inputs[label]
            return current, through
        except (AttributeError, LookupError, TypeError) as exc:
            raise ValueError('The selected row disappeared') from exc
