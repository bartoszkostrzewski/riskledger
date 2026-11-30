"""Graf zależności aktywów z bazy: efektywne oceny CIA (dziedziczenie) i listy powiązań do odpowiedzi API.

Liczony raz na żądanie dla wszystkich aktywów w ewidencji – organizacja z sektora MŚP ma ich setki, nie miliony.
Zarchiwizowane aktywa wypadają z grafu: nie przekazują ocen i nie dziedziczą ich (mają tylko własne).
"""
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assets.inheritance import Cia, effective_cia
from app.assets.models import Asset, AssetDependency


@dataclass(frozen=True)
class Graph:
    effective: dict[int, Cia] = field(default_factory=dict)
    supports: dict[int, set[int]] = field(default_factory=dict)        # aktywo → aktywa podstawowe, które wspiera
    supported_by: dict[int, set[int]] = field(default_factory=dict)    # aktywo → aktywa, które je wspierają
    names: dict[int, str] = field(default_factory=dict)


def own_cia(asset: Asset) -> Cia:
    return Cia(asset.confidentiality, asset.integrity, asset.availability)


def load_graph(db: Session) -> Graph:
    rows = db.execute(select(Asset.id, Asset.name, Asset.confidentiality, Asset.integrity, Asset.availability)
                      .where(Asset.archived_at.is_(None))).all()
    own = {r.id: Cia(r.confidentiality, r.integrity, r.availability) for r in rows}
    supports: dict[int, set[int]] = {}
    supported_by: dict[int, set[int]] = {}
    for supporting, primary in db.execute(select(AssetDependency.supporting_asset_id,
                                                 AssetDependency.primary_asset_id)).all():
        if supporting in own and primary in own:
            supports.setdefault(supporting, set()).add(primary)
            supported_by.setdefault(primary, set()).add(supporting)
    return Graph(effective_cia(own, supports), supports, supported_by, {r.id: r.name for r in rows})


def effective_of(graph: Graph, asset: Asset) -> Cia:
    """Efektywne oceny aktywa; poza grafem (zarchiwizowane) – własne."""
    return graph.effective.get(asset.id, own_cia(asset))


def effective_criticality(db: Session, assets: list[Asset]) -> dict[int, int]:
    graph = load_graph(db)
    return {a.id: effective_of(graph, a).criticality for a in assets}
