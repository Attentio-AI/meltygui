"""Patch live definitions in place and keep them canonical when their source moves between modules.

The module swap that uses these is `code/hotswap.py`."""
import inspect
import gc
import sys
import types

from meltygui.core.melty import Melty
# A function may run a dispatcher in place of its own code (core/runtime/dispatch.py): its code is
# read and written through these, so an edit reaches the code the dispatcher runs.
from meltygui.core.runtime.dispatch import code as code_of, recode, sync


def _patch_nested_functions(previous, replacement, namespace):
    """Update existing factory-created callbacks without recreating closures."""
    def nested_codes(code):
        result = {}
        for child in code.co_consts:
            if isinstance(child, types.CodeType):
                if not child.co_name.startswith("<"):
                    result[child.co_qualname] = child
                result.update(nested_codes(child))
        return result

    fresh = nested_codes(replacement)
    if not fresh:
        return lambda: None
    edits = []
    # Earlier factory-only swaps can leave callbacks more than one code
    # generation behind. Match their defining namespace, source and qualified
    # local name rather than only referrers of the immediately previous code.
    for function in gc.get_objects():
        if type(function) is not types.FunctionType or function.__globals__ is not namespace:
            continue
        old_code = code_of(function)
        new_code = fresh.get(old_code.co_qualname)
        if (new_code is None or new_code is old_code
                or old_code.co_filename != previous.co_filename):
            continue
        if old_code.co_freevars != new_code.co_freevars:
            raise ValueError(f"cannot preserve live closure for {old_code.co_qualname}: free variables changed")
        edits.append((function, old_code, new_code))
    for function, _old_code, new_code in edits:
        recode(function, new_code)

    def restore():
        for function, old_code, _new_code in edits:
            recode(function, old_code)
    return restore


def patch_function(live, replacement, *, force=False):
    """Patch in place, retaining the defining namespace after a source move.

    Python cannot reassign a function's __globals__. For a relocated function,
    its original identity becomes a small forwarding entry point; __wrapped__
    exposes the actual source implementation to inspection and later edits.
    Normal edits still patch code directly and pay no forwarding cost.
    """
    previous = (code_of(live), live.__defaults__, live.__kwdefaults__,
                dict(live.__annotations__), live.__doc__, live.__module__,
                live.__qualname__, dict(live.__dict__))
    previous_target = Melty.relocated_functions.get(id(live))
    target = inspect.unwrap(live) if live.__dict__.get('__melty_relocated__') else live
    target_previous = (code_of(target), target.__defaults__, target.__kwdefaults__,
                       dict(target.__annotations__), target.__doc__, target.__module__,
                       target.__qualname__)

    if force and replacement.__globals__ is live.__globals__:
        target = live
        live.__dict__.pop('__wrapped__', None)
        live.__dict__.pop('__melty_relocated__', None)
        Melty.relocated_functions.pop(id(live), None)

    restore_nested = None
    if target.__globals__ is replacement.__globals__:
        restore_nested = _patch_nested_functions(code_of(target), code_of(replacement), target.__globals__)
        recode(target, code_of(replacement))
        target.__defaults__ = replacement.__defaults__
        target.__kwdefaults__ = replacement.__kwdefaults__
        target.__annotations__ = replacement.__annotations__
        target.__doc__ = replacement.__doc__
        target.__module__ = replacement.__module__
        target.__qualname__ = replacement.__qualname__
        sync(target)
    else:
        # Keep existing lexical state when the free-variable contract survives.
        implementation = replacement
        if code_of(target).co_freevars and code_of(target).co_freevars == code_of(replacement).co_freevars:
            implementation = types.FunctionType(
                code_of(replacement), replacement.__globals__, replacement.__name__,
                replacement.__defaults__, target.__closure__)
            implementation.__kwdefaults__ = replacement.__kwdefaults__
            implementation.__annotations__ = replacement.__annotations__
            implementation.__doc__ = replacement.__doc__
            implementation.__qualname__ = replacement.__qualname__
        Melty.relocated_functions[id(live)] = implementation
        captures = [f'capture_{index}' for index in range(len(live.__closure__ or ()))]
        capture_line = f'        ({", ".join(captures)},)\n' if captures else ''
        source = (
            f'def make_entry({", ".join(captures)}):\n'
            '    def entry(*args, **kwargs):\n'
            + capture_line
            + '        from meltygui.core.melty import Melty\n'
            + f'        return Melty.relocated_functions[{id(live)}](*args, **kwargs)\n'
            + '    return entry\n')
        namespace = {}
        exec(compile(source, '<melty definition relocation>', 'exec'), namespace)
        entry = namespace['make_entry'](*([None] * len(captures)))
        recode(live, entry.__code__)
        live.__defaults__ = None
        live.__kwdefaults__ = None
        live.__wrapped__ = implementation
        live.__melty_relocated__ = True
        live.__annotations__ = replacement.__annotations__
        live.__doc__ = replacement.__doc__
    live.__module__ = replacement.__module__
    live.__qualname__ = replacement.__qualname__

    def restore():
        if restore_nested is not None:
            restore_nested()
        (code, live.__defaults__, live.__kwdefaults__, annotations,
         live.__doc__, live.__module__, live.__qualname__, attributes) = previous
        recode(live, code)
        live.__annotations__ = annotations
        live.__dict__.clear()
        live.__dict__.update(attributes)
        sync(live)
        if target is not live:
            (code, target.__defaults__, target.__kwdefaults__, annotations,
             target.__doc__, target.__module__, target.__qualname__) = target_previous
            recode(target, code)
            target.__annotations__ = annotations
            sync(target)
        if previous_target is None:
            Melty.relocated_functions.pop(id(live), None)
        else:
            Melty.relocated_functions[id(live)] = previous_target
    return restore


def canonicalize_definitions(replacements):
    """Rebind exports and type-bearing function metadata to the live objects.

    Only exact object identities are replaced, never names shared by unrelated
    modules. Runtime instances and arbitrary application object graphs are not
    traversed. Closure metadata matters for zero-argument super() in relocated
    methods.
    """
    # Keep the original alive too: replaced tuples/signatures can otherwise
    # be freed mid-walk and their ids reused by later function metadata.
    seen = {}

    def replace(value):
        pair = replacements.get(id(value))
        if pair is not None and pair[0] is value:
            return pair[1]
        identity = id(value)
        if identity in seen:
            return seen[identity][1]
        seen[identity] = (value, value)
        if isinstance(value, dict):
            for key, item in list(value.items()):
                new_key, new_item = replace(key), replace(item)
                if new_key is not key:
                    del value[key]
                if new_key is not key or new_item is not item:
                    value[new_key] = new_item
        elif isinstance(value, list):
            for index, item in enumerate(value):
                value[index] = replace(item)
        elif isinstance(value, tuple):
            result = tuple(replace(item) for item in value)
            if any(a is not b for a, b in zip(result, value)):
                seen[identity] = (value, result)
                return result
        elif isinstance(value, inspect.Parameter):
            result = value.replace(annotation=replace(value.annotation), default=replace(value.default))
            seen[identity] = (value, result)
            return result
        elif isinstance(value, inspect.Signature):
            result = value.replace(parameters=[replace(p) for p in value.parameters.values()],
                                   return_annotation=replace(value.return_annotation))
            seen[identity] = (value, result)
            return result
        return value

    visited_functions = set()

    def function_metadata(function):
        if id(function) in visited_functions:
            return
        visited_functions.add(id(function))
        function.__annotations__ = replace(function.__annotations__)
        function.__defaults__ = replace(function.__defaults__)
        function.__kwdefaults__ = replace(function.__kwdefaults__)
        for cell in function.__closure__ or ():
            try:
                value = cell.cell_contents
            except ValueError:
                continue
            replacement = replace(value)
            if replacement is not value:
                cell.cell_contents = replacement
            if isinstance(replacement, types.FunctionType):
                function_metadata(replacement)
        wrapped = function.__dict__.get('__wrapped__')
        if isinstance(wrapped, types.FunctionType):
            function_metadata(wrapped)

    def definition_metadata(value):
        if isinstance(value, types.FunctionType):
            function_metadata(value)
        elif isinstance(value, type):
            # A re-executed subclass points at freshly compiled bases. Keep its
            # inheritance on the same live definitions as imports and closures.
            bases = tuple(replace(base) for base in value.__bases__)
            if bases != value.__bases__:
                value.__bases__ = bases
            for member in vars(value).values():
                if isinstance(member, types.FunctionType):
                    function_metadata(member)
                elif isinstance(member, (staticmethod, classmethod)):
                    function_metadata(member.__func__)
                elif isinstance(member, property):
                    for function in (member.fget, member.fset, member.fdel):
                        if function is not None:
                            function_metadata(function)

    for fresh, live in replacements.values():
        definition_metadata(fresh)
        definition_metadata(live)
    for module in tuple(sys.modules.values()):
        if not isinstance(module, types.ModuleType):
            continue
        touched = False
        for name, value in tuple(vars(module).items()):
            pair = replacements.get(id(value))
            if pair is not None and pair[0] is value:
                vars(module)[name] = pair[1]
                touched = True
        if touched:
            for value in tuple(vars(module).values()):
                definition_metadata(value)
