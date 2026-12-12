import builtins
import math
import re
import time

import numpy as np

_ALLOWED_BUILTINS = (
    "len", "str", "int", "float", "bool", "list", "dict", "tuple", "set",
    "min", "max", "sum", "any", "all", "abs", "round", "sorted",
    "enumerate", "range", "isinstance", "print", "True", "False", "None",
    "getattr", "hasattr", "zip", "map", "filter", "repr", "format",
)


def build_namespace(code: str, filename: str = "<block>") -> dict:
    safe = {name: getattr(builtins, name) for name in _ALLOWED_BUILTINS if hasattr(builtins, name)}
    # numpy array methods (mean, max, ...) resolve helpers through __import__;
    # this is user-authored automation code, not a security boundary.
    safe["__import__"] = builtins.__import__
    namespace: dict = {
        "__builtins__": safe,
        "re": re,
        "math": math,
        "time": time,
        "np": np,
    }
    exec(compile(code, filename, "exec"), namespace, namespace)
    return namespace
