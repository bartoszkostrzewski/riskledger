"""Hashowanie haseł – czysta logika bez FastAPI/ORM."""
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError

_hasher = PasswordHash.recommended()  # Argon2id z zalecanymi parametrami

# Hash porównywany, gdy konto nie istnieje: odpowiedź trwa tyle samo, więc po czasie
# nie da się odgadnąć, które adresy e-mail mają konta (enumeracja użytkowników).
_DUMMY_HASH = _hasher.hash("dummy-password-for-constant-time")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, hashed: str | None) -> bool:
    if hashed is None:
        _hasher.verify(password, _DUMMY_HASH)
        return False
    try:
        return _hasher.verify(password, hashed)
    except UnknownHashError:
        return False
