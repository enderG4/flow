from flow.engine.context import ExecutionContext


def test_context_defaults_are_independent():
    a, b = ExecutionContext(), ExecutionContext()
    a.vars["x"] = 1
    assert b.vars == {}
    assert a.matches == [] and a.text == ""
