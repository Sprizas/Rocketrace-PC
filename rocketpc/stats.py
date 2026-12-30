import math
from dataclasses import asdict, dataclass


@dataclass
class Stats:
    completed: int = 0
    success: int = 0
    runtime: float = 0
    to_max: float = 0
    cycle_total: float = 0
    fastest: float = 0
    recoveries: int = 0

    def validate(self):
        if (
            not all(
                isinstance(n, (float, int)) and math.isfinite(n) and n >= 0
                for n in asdict(self).values()
            )
            or self.success > self.completed
        ):
            raise ValueError("Invalid statistics")
        return self

    def record(self, cycle, to_max):
        self.completed += 1
        self.cycle_total += cycle
        if to_max is not None:
            self.success += 1
            self.to_max += to_max
            self.fastest = min(self.fastest or cycle, cycle)

    def display(self):
        def span(s):
            return f"{s:.1f} s" if s else "—"

        h, s = divmod(int(self.runtime), 3600)
        return {
            "Completed": str(self.completed),
            "×12 cycles": str(self.success),
            "Failed": str(self.completed - self.success),
            "Success": f"{100 * self.success / self.completed:.1f}%"
            if self.completed
            else "—",
            "×12 / hour": f"{3600 * self.success / self.runtime:.1f}"
            if self.runtime
            else "—",
            "Avg to ×12": span(self.to_max / max(1, self.success)),
            "Avg cycle": span(self.cycle_total / max(1, self.completed)),
            "Fastest ×12 cycle": span(self.fastest),
            "Active time": f"{h:02}:{s // 60:02}:{s % 60:02}",
            "Recoveries": str(self.recoveries),
        }
