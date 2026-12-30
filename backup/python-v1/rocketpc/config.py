import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path

HOME = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "RocketRacePC"
KEYS = tuple("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789") + ("LEFT", "RIGHT", "UP", "DOWN")
BINDINGS = ("up", "left", "down", "right", "back")
RANGES = {
    "fps": (20, 60),
    "steering": (40, 180),
    "rings": (50, 150),
    "avoidance": (0, 200),
    "walk_ms": (100, 3000),
    "settle_ms": (200, 3000),
    "attempts": (1, 6),
    "latency_ms": (0, 250),
}


@dataclass
class Config:
    up: str = "W"
    left: str = "A"
    down: str = "S"
    right: str = "D"
    back: str = "S"
    restart: bool = True
    dry: bool = False
    fps: int = 45
    steering: int = 100
    rings: int = 100
    avoidance: int = 100
    walk_ms: int = 850
    settle_ms: int = 650
    attempts: int = 3
    latency_ms: int = 65

    def validate(self):
        for key, (a, b) in RANGES.items():
            n = getattr(self, key)
            if type(n) is not int or not a <= n <= b:
                raise ValueError(f"Check {key} ({a}–{b}).")
        if (
            any(getattr(self, k) not in KEYS for k in BINDINGS)
            or len({getattr(self, k) for k in BINDINGS[:4]}) != 4
        ):
            raise ValueError("Choose four distinct flight keys.")
        if type(self.restart) is not bool or type(self.dry) is not bool:
            raise ValueError("Invalid switches.")
        return self


def read(name, cls):
    try:
        values = json.loads((HOME / name).read_text(encoding="utf8"))
        obj = cls(**{f.name: values[f.name] for f in fields(cls) if f.name in values})
        return obj.validate()
    except (OSError, ValueError, TypeError, KeyError):
        return cls()


def save(name, obj):
    HOME.mkdir(parents=True, exist_ok=True)
    file = HOME / name
    tmp = file.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(obj), indent=2), encoding="utf8")
    tmp.replace(file)
