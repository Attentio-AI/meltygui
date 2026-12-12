"""Temporarily redirect calls through the original Python function object, including old references."""
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from types import FunctionType

installed = {}


@lru_cache(64)
def trampoline(count):
    names = ', '.join(f'cell{i}' for i in range(count))
    source = (f'def outer({names}):\n'
              '    def forward(*args, **kwargs):\n'
              f'        if False: ({names})\n'
              "        call = '__melty_dispatch__'\n"
              '        return call(args, kwargs)\n'
              '    return forward\n')
    namespace = {}
    exec(source, namespace)
    return namespace['outer'](*([None] * count)).__code__


def original(function):
    if isinstance(function, FunctionType) and function in installed:
        return installed[function][3]
    return function


@contextmanager
def redirect(function, handler):
    held = installed.get(function)
    if held is None:
        code = function.__code__
        body = FunctionType(code, function.__globals__, function.__name__, function.__defaults__, function.__closure__)
        body.__kwdefaults__ = function.__kwdefaults__
        current = ContextVar('melty_function_handler', default=None)
        users = []

        def call(args, kwargs):
            handler = current.get()
            if handler is None:
                return body(*args, **kwargs)
            return handler(function, body, args, kwargs)

        proxy = trampoline(len(code.co_freevars))
        forward = proxy.replace(co_consts=tuple(call if c == '__melty_dispatch__' else c for c in proxy.co_consts))
        function.__code__ = forward
        installed[function] = held = (current, code, forward, body, users)
    current, original, forward, body, users = held
    token = current.set(handler)
    users.append(token)
    try:
        yield
    finally:
        current.reset(token)
        users.remove(token)
        if not users:
            del installed[function]
            if function.__code__ is forward:
                function.__code__ = original
