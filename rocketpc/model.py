"""Small immutable observations and input plans. Coordinates are in the analysis image."""

from dataclasses import dataclass, field
from enum import StrEnum


class Screen(StrEnum):
    UNKNOWN = "Searching"
    LOBBY = "Entrance"
    MENU = "Race menu"
    LOADING = "Teleport"
    READY = "Countdown"
    FLIGHT = "Flight"
    DIALOG = "End Rocket Race?"
    FINISH = "Score"
    RETURN = "Returning"
    REWARDS = "Rewards"


@dataclass(frozen=True)
class Mark:
    x: float
    y: float
    r: float
    quality: float = 1.0
    kind: str = "ring"


@dataclass(frozen=True)
class Gauge:
    level: int = 1
    fill: float = 0.0
    confidence: float = 0.0
    stars: tuple = ()
    rect: tuple = ()


@dataclass
class View:
    screen: Screen = Screen.UNKNOWN
    button: tuple | None = None
    gauge: Gauge = field(default_factory=Gauge)
    hp: int | None = None
    player: Mark | None = None
    rings: list[Mark] = field(default_factory=list)
    hazards: list[Mark] = field(default_factory=list)
    width: int = 960
    height: int = 536
    tooltip: bool = False


@dataclass(frozen=True)
class Plan:
    keys: tuple = ()
    click: tuple | None = None
    reason: str = ""
    target: Mark | None = None
    until: float | None = None
    park: tuple | None = None
