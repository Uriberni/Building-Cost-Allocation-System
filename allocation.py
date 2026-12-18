"""Allocate one billing period with exact integer arithmetic."""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Meter:
    unit: str
    area: int
    previous: int
    current: int

    @property
    def usage(self):
        return self.current - self.previous


def split(cents: int, weights: dict[str, int]) -> dict[str, int]:
    """Distribute residual cents by largest remainder, breaking ties by unit ID."""
    if type(cents) is not int or cents < 0:
        raise ValueError("Charges must be non-negative integer cents")
    if any(type(w) is not int or w < 0 for w in weights.values()):
        raise ValueError("Weights must be non-negative integers")
    total = sum(weights.values())
    if not total:
        if cents:
            raise ValueError("Cannot distribute a charge without positive weights")
        return dict.fromkeys(weights, 0)

    shares, remainders = {}, {}
    for unit, weight in weights.items():
        shares[unit], remainders[unit] = divmod(cents * weight, total)
    order = sorted(weights, key=lambda u: (-remainders[u], u))
    for unit in order[:cents - sum(shares.values())]:
        shares[unit] += 1
    return shares


STRATEGIES = {
    "area": "Floor area",
    "equal": "Equal per unit",
    "mixed": "50% area + 50% equal",
}


def fixed_weights(areas, strategy):
    if strategy == "area":
        return areas
    if strategy == "equal":
        return dict.fromkeys(areas, 1)
    if strategy == "mixed":
        # (area / total + 1 / count) / 2, scaled to integer weights.
        total, count = sum(areas.values()), len(areas)
        return {unit: area * count + total for unit, area in areas.items()}
    raise ValueError("Unknown fixed-charge strategy")


def allocate(meters: list[Meter], fixed: int, variable: int, strategy="area"):
    """Return one row per apartment, with both charge components in cents."""
    if not meters:
        raise ValueError("No meter readings")
    areas, usage = {}, {}
    for meter in meters:
        key = meter.unit
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,23}", key) or key in areas:
            raise ValueError("Unit IDs must be unique uppercase codes")
        if any(type(x) is not int for x in (meter.area, meter.previous, meter.current)):
            raise ValueError("Use integer areas and meter readings")
        if meter.area <= 0 or meter.previous < 0 or meter.usage < 0:
            raise ValueError(f"{key}: check area and cumulative readings")
        areas[key], usage[key] = meter.area, meter.usage

    base = split(fixed, fixed_weights(areas, strategy))
    energy = split(variable, usage)
    return [(u, areas[u], usage[u], base[u], energy[u], base[u] + energy[u])
            for u in sorted(areas)]
