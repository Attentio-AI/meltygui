class FieldMeta(type):
    """Metaclass of DictConversion: plain values in a class body are field defaults.
    They are listed in `__field_defaults__` (load_save_v2 seeds restored objects
    from it) and copied onto each new instance that its __init__ did not set."""

    def __new__(mcls, name, bases, namespace):
        cls = super().__new__(mcls, name, bases, namespace)
        cls.__field_defaults__ = {
            key: value for key, value in namespace.items()
            if not (key.startswith("__") and key.endswith("__"))
            and not callable(value) and not isinstance(value, (staticmethod, classmethod, property))}
        return cls

    def __call__(cls, *args, **kwargs):
        obj = super().__call__(*args, **kwargs)
        for key, value in cls.__field_defaults__.items():
            if key not in obj.__dict__:
                setattr(obj, key, value)
        return obj
