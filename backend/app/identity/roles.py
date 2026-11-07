"""Role użytkowników – czysty moduł, z którego korzysta też silnik uprawnień (bez zależności od ORM)."""
import enum


class Role(str, enum.Enum):
    ADMIN = "admin"
    RISK_MANAGER = "risk_manager"  # także rola audytorska
    ASSET_OWNER = "asset_owner"
    BOARD = "board"                # odczyt, raporty


ROLE_LABEL: dict[Role, str] = {
    Role.ADMIN: "Administrator",
    Role.RISK_MANAGER: "Risk Manager",
    Role.ASSET_OWNER: "Właściciel aktywa",
    Role.BOARD: "Zarząd",
}
