from flow.blocks.base import BlockSpec
from flow.engine.registry import BlockRegistry


class Echo(BlockSpec):
    type, label, description = "echo", "Echo", "test block"

    def run(self, node, ctx, env):
        return "out"


def test_registry_register_and_get():
    reg = BlockRegistry()
    reg.register(Echo())
    assert reg.get("echo").label == "Echo"
    assert [s.type for s in reg.all()] == ["echo"]


def test_default_ports_include_error():
    assert Echo().ports(None) == ["out", "error"]
