import enum


class Action(str, enum.Enum):
    """Operacje podlegające autoryzacji. Wartość trafia do pola `can` w odpowiedziach API."""

    # Konta
    USER_LIST = "user_list"
    USER_READ = "user_read"
    USER_CREATE = "user_create"
    USER_UPDATE = "user_update"
    USER_DIRECTORY = "user_directory"   # imię, nazwisko i rola – do wyboru właściciela lub wykonawcy
    USER_GRANT_ROLE = "user_grant_role"   # nadanie roli bezpośrednio (bez wniosku)

    # Wnioski o role uprzywilejowane
    ROLE_REQUEST_CREATE = "role_request_create"
    ROLE_REQUEST_LIST = "role_request_list"
    ROLE_REQUEST_APPROVE = "role_request_approve"
    ROLE_REQUEST_REJECT = "role_request_reject"

    # Aktywa
    ASSET_LIST = "asset_list"
    ASSET_LIST_ARCHIVED = "asset_list_archived"
    ASSET_READ = "asset_read"
    ASSET_CREATE = "asset_create"
    ASSET_UPDATE = "asset_update"
    ASSET_CHANGE_OWNER = "asset_change_owner"
    ASSET_ARCHIVE = "asset_archive"
    ASSET_RESTORE = "asset_restore"

    # Zagrożenia
    THREAT_LIST = "threat_list"
    THREAT_LIST_ARCHIVED = "threat_list_archived"
    THREAT_READ = "threat_read"
    THREAT_CREATE = "threat_create"
    THREAT_UPDATE = "threat_update"
    THREAT_ARCHIVE = "threat_archive"
    THREAT_RESTORE = "threat_restore"

    # Audit log
    AUDIT_READ = "audit_read"           # cały dziennik (audytor)
    AUDIT_READ_OWN = "audit_read_own"   # wyłącznie własne działania
