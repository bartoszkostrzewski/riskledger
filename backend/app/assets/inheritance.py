"""Zależności aktywów (czysty moduł): aktywa wspierające dziedziczą oceny CIA aktywów podstawowych.

Podejście z identyfikacji na podstawie procesów biznesowych (aktywa podstawowe – informacje i procesy, aktywa
wspierające – sprzęt, oprogramowanie, usługi, ludzie, lokalizacje): naruszenie aktywa wspierającego narusza
wspierane informacje, więc jego ocena nie może być niższa od ich ocen. Efektywna ocena = maksimum (osobno dla
poufności, integralności i dostępności) z własnej oceny i efektywnych ocen wszystkich aktywów, które wspiera –
także pośrednio (serwer → aplikacja → baza klientów). Własne oceny zostają zapisane bez zmian.
"""
from collections.abc import Iterable, Mapping
from typing import NamedTuple


class Cia(NamedTuple):
    confidentiality: int
    integrity: int
    availability: int

    @property
    def criticality(self) -> int:
        return max(self)


def _max(a: Cia, b: Cia) -> Cia:
    return Cia(*(max(x, y) for x, y in zip(a, b, strict=True)))


def effective_cia(own: Mapping[int, Cia], supports: Mapping[int, Iterable[int]]) -> dict[int, Cia]:
    """Efektywne oceny wszystkich aktywów z `own`. `supports[x]` – aktywa podstawowe, które wspiera x.

    Krawędzie do aktywów spoza `own` (np. zarchiwizowanych) są pomijane. Cykl to błąd danych (ValueError);
    nowej zależności tworzącej cykl nie da się dodać (`creates_cycle`).
    """
    result: dict[int, Cia] = {}
    visiting: set[int] = set()

    def visit(asset_id: int) -> Cia:
        if asset_id in result:
            return result[asset_id]
        if asset_id in visiting:
            raise ValueError(f"Cykl zależności aktywów przez aktywo {asset_id}")
        visiting.add(asset_id)
        value = own[asset_id]
        for primary in supports.get(asset_id, ()):
            if primary in own:
                value = _max(value, visit(primary))
        visiting.discard(asset_id)
        result[asset_id] = value
        return value

    for asset_id in own:
        visit(asset_id)
    return result


def creates_cycle(supports: Mapping[int, Iterable[int]], supporting: int, primary: int) -> bool:
    """Czy dodanie „`supporting` wspiera `primary`” zamknie cykl (także pętlę na samym sobie)."""
    if supporting == primary:
        return True
    # Cykl powstaje, gdy od `primary` da się dojść po krawędziach „wspiera” z powrotem do `supporting`.
    stack, seen = [primary], {primary}
    while stack:
        for nxt in supports.get(stack.pop(), ()):
            if nxt == supporting:
                return True
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return False
