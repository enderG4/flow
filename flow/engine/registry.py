from flow.blocks.base import BlockSpec


class BlockRegistry:
    def __init__(self) -> None:
        self._specs: dict[str, BlockSpec] = {}

    def register(self, spec: BlockSpec) -> None:
        self._specs[spec.type] = spec

    def get(self, type: str) -> BlockSpec:
        return self._specs[type]

    def all(self) -> list[BlockSpec]:
        return list(self._specs.values())
