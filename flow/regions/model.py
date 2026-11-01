from dataclasses import dataclass


@dataclass(frozen=True)
class Region:
    id: str
    name: str
    x: int
    y: int
    w: int
    h: int

    @property
    def right(self) -> int:
        return self.x + self.w

    @property
    def bottom(self) -> int:
        return self.y + self.h

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "x": self.x, "y": self.y, "w": self.w, "h": self.h}

    @staticmethod
    def from_dict(d: dict) -> "Region":
        return Region(d["id"], d["name"], int(d["x"]), int(d["y"]), int(d["w"]), int(d["h"]))
