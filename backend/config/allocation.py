from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from typing import Hashable, Iterable, Mapping, Sequence, TypeVar

CATEGORIES = ("D", "P", "K", "N", "W")
MAX_COST_OBJECTS = 2

Key = TypeVar("Key", bound=Hashable)

@dataclass(frozen=True)
class Stage: 
    start: datetime
    end: datetime
    cost_object: Hashable
    city: str = ""


def cost_objects(stages: Sequence[Stage]) -> list[Hashable]:
    return list(dict.fromkeys(stage.cost_object for stage in stages))


def cost_objects_error(objects: Sequence[Hashable]) -> str | None:
    blocks = [item for index, item in enumerate(objects) if index == 0 or objects[index - 1] != item]
    if len(set(blocks)) > MAX_COST_OBJECTS:
        return (
            f"Wybrano więcej niż {MAX_COST_OBJECTS} budżety. Popraw wybór - system pozwala obecnie "
            f"rozliczyć koszty delegacji na najwyżej {MAX_COST_OBJECTS} budżety."
        )
    if len(blocks) != len(set(blocks)):
        return "Etapy jednego obiektu kosztowego muszą następować bezpośrednio po sobie."
    return None


def place_key(name: str) -> str:
    text = (name or "").lower().replace("ł", "l")
    text = "".join(char for char in unicodedata.normalize("NFKD", text) if not unicodedata.combining(char))
    return " ".join(text.split())

def split_by_weights(amount: Decimal, weights: Mapping[Key, Fraction]) -> dict[Key, Decimal]:
    total = sum(weights.values(), Fraction(0))
    if total <= 0:
        raise ValueError("Klucz podziałowy: suma wag musi być dodatnia.")
    keys = list(weights)
    cents = int(amount * 100)
    exact = [cents * Fraction(weights[key]) / total for key in keys]
    result = [value.numerator // value.denominator for value in exact]
    leftover = cents - sum(result)
    by_remainder = sorted(range(len(keys)), key=lambda index: (-(exact[index] - result[index]), index))
    for index in by_remainder[:leftover]:
        result[index] += 1
    return {key: (Decimal(value) / 100).quantize(Decimal("0.01")) for key, value in zip(keys, result)}


def _microseconds(delta: timedelta) -> Fraction:
    return Fraction(max(delta, timedelta(0)) // timedelta(microseconds=1))


def time_weights(trip_start: datetime, trip_end: datetime, stages: Sequence[Stage]) -> dict[Hashable, Fraction]:
    weights = {item: Fraction(0) for item in cost_objects(stages)}
    weights[stages[0].cost_object] += _microseconds(stages[0].start - trip_start)
    for index, stage in enumerate(stages):
        weights[stage.cost_object] += _microseconds(stage.end - stage.start)
        if index + 1 < len(stages):
            following = stages[index + 1]
            gap = _microseconds(following.start - stage.end)
            weights[stage.cost_object] += gap / 2
            weights[following.cost_object] += gap / 2
    weights[stages[-1].cost_object] += _microseconds(trip_end - stages[-1].end)
    return weights


def night_owner(midnight: datetime, stages: Sequence[Stage]) -> Hashable:
    return next((stage.cost_object for stage in stages if stage.end > midnight), stages[-1].cost_object)


def night_weights(nights: Iterable[tuple[datetime, Fraction]], stages: Sequence[Stage]) -> dict[Hashable, Fraction]:
    weights = {item: Fraction(0) for item in cost_objects(stages)}
    for midnight, value in nights:
        weights[night_owner(midnight, stages)] += value
    return weights


def day_objects(start: datetime, end: datetime, stages: Sequence[Stage]) -> list[Hashable]:
    found = [stage.cost_object for stage in stages if stage.start < end and stage.end > start]
    if not found:
        before = [stage.cost_object for stage in stages if stage.end <= start][-1:]
        after = [stage.cost_object for stage in stages if stage.start >= end][:1]
        found = before + after
    return list(dict.fromkeys(found))


def day_weights(days: Iterable[tuple[datetime, datetime, Fraction]], stages: Sequence[Stage]) -> dict[Hashable, Fraction]:
    weights = {item: Fraction(0) for item in cost_objects(stages)}
    for start, end, value in days:
        objects = day_objects(start, end, stages)
        for item in objects:
            weights[item] += value / len(objects)
    return weights


def outbound_and_return(
    routes: Sequence[tuple[str, str]], first_place: str, last_place: str,
    departure: str = "", arrival: str = "",
) -> tuple[list[int], list[int]] | None:
    first, last = place_key(first_place), place_key(last_place)
    if first and first == place_key(departure):
        arrive = -1
    else:
        arrive = next((index for index, (_, to) in enumerate(routes) if place_key(to) == first), None)
    if last and last == place_key(arrival):
        leave = len(routes)
    else:
        leave = next(
            (index for index in reversed(range(len(routes))) if place_key(routes[index][0]) == last), None
        )
    if arrive is None or leave is None or leave <= arrive:
        return None
    return list(range(arrive + 1)), list(range(leave, len(routes)))


def route_weights(
    values: Sequence[Fraction], routes: Sequence[tuple[str, str]], stages: Sequence[Stage],
    departure: str = "", arrival: str = "",
) -> dict[Hashable, Fraction] | None:
    first, last = stages[0].cost_object, stages[-1].cost_object
    if first == last:
        return {first: Fraction(1)}
    found = outbound_and_return(routes, stages[0].city, stages[-1].city, departure, arrival)
    if found is None:
        return None
    outbound, back = found
    weights = {
        first: 2 * sum((values[index] for index in outbound), Fraction(0)),
        last: 2 * sum((values[index] for index in back), Fraction(0)),
    }
    return weights if sum(weights.values()) > 0 else None
