from dataclasses import dataclass


@dataclass(frozen=True)
class Decision:
    """Wynik autoryzacji.

    basis: podstawa uprawnienia (np. "role", "asset_owner"), zapisywana przy decyzjach.
    hide: odmowa ma wyglądać jak brak obiektu (404), żeby nie zdradzać jego istnienia.
    exception: oznaczenie wyjątku od rozdziału obowiązków, widoczne dla audytora.
    """
    allowed: bool
    reason: str = ""
    basis: str | None = None
    hide: bool = False
    exception: str | None = None

    def __bool__(self) -> bool:
        return self.allowed


def allow(basis: str = "role", *, exception: str | None = None) -> Decision:
    return Decision(True, basis=basis, exception=exception)


def deny(reason: str, *, hide: bool = False) -> Decision:
    return Decision(False, reason=reason, hide=hide)
