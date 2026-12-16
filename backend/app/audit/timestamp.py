"""Znaczniki czasu RFC 3161 (czysty moduł, bez sieci i bazy).

Zewnętrzny urząd znacznika czasu (TSA) podpisuje skrót SHA-256 i datę. Taki token dowodzi, że łańcuch audit logu
miał dany stan najpóźniej w chwili `genTime` – niezależnie od serwera aplikacji, którego zegar i klucze mogą być
w rękach napastnika. Do TSA trafia WYŁĄCZNIE skrót, nigdy treść dziennika.

Struktury ASN.1 (TimeStampReq/Resp, TSTInfo, CMS) koduje i dekoduje asn1crypto; podpis tokenu sprawdza
cryptography. Weryfikacja obejmuje: status odpowiedzi, skrót (`messageImprint`), nonce, atrybuty podpisu
(typ treści i jej skrót), sam podpis oraz to, że certyfikat podpisujący jest zaufany i służy do znakowania czasem.
"""
import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime

from asn1crypto import cms, core, tsp
from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.x509.oid import ExtendedKeyUsageOID

GRANTED = ("granted", "granted_with_mods")
_HASHES = {"sha256": hashes.SHA256, "sha384": hashes.SHA384, "sha512": hashes.SHA512}


class TimeStampResp(core.Sequence):
    """TimeStampResp zgodnie z RFC 3161: token jest OPCJONALNY (TSA go nie dołącza przy odmowie).

    asn1crypto wymaga tokenu zawsze, więc odmowy z prawdziwego TSA nie dałoby się odczytać jego klasą.
    """
    _fields = [
        ("status", tsp.PKIStatusInfo),
        ("time_stamp_token", cms.ContentInfo, {"optional": True}),
    ]


class TimestampError(Exception):
    """Odpowiedź TSA nie potwierdza naszego skrótu (odmowa, inny skrót lub nonce, zły podpis)."""


@dataclass(frozen=True)
class Timestamp:
    response: bytes          # cała odpowiedź DER (TimeStampResp) – plik .tsr dla `openssl ts -verify`
    gen_time: datetime       # czas z podpisanego tokenu (UTC)
    tsa_name: str | None     # nazwa TSA z tokenu (pole `tsa`), jeśli ją podał
    serial_number: int


def new_nonce() -> int:
    """Losowa liczba w zapytaniu: TSA musi ją odesłać, więc nie da się podsunąć starej odpowiedzi."""
    return secrets.randbits(64)


def build_request(digest: bytes, nonce: int) -> bytes:
    """TimeStampReq dla skrótu SHA-256, z nonce i prośbą o certyfikat TSA w tokenie (`certReq`)."""
    if len(digest) != hashlib.sha256().digest_size:
        raise ValueError("Znacznik czasu pobieramy dla skrótu SHA-256 (32 bajty)")
    return tsp.TimeStampReq({
        "version": "v1",
        "message_imprint": {"hash_algorithm": {"algorithm": "sha256"}, "hashed_message": digest},
        "nonce": nonce,
        "cert_req": True,
    }).dump()


def _load(response: bytes) -> tuple[TimeStampResp, cms.SignedData, tsp.TSTInfo]:
    try:
        resp = TimeStampResp.load(response)
        status = resp["status"]["status"].native
    except (ValueError, TypeError) as exc:
        raise TimestampError(f"Nieczytelna odpowiedź TSA: {exc}") from None
    if status not in GRANTED:
        texts = resp["status"]["status_string"].native or []
        failure = resp["status"]["fail_info"].native
        raise TimestampError(f"TSA odmówił znacznika czasu: {status} {failure or ''} {' '.join(texts)}".strip())
    token = resp["time_stamp_token"]
    if token.native is None:
        raise TimestampError("Odpowiedź TSA nie zawiera tokenu")
    if token["content_type"].native != "signed_data":
        raise TimestampError("Token TSA nie jest podpisaną strukturą CMS (SignedData)")
    signed = token["content"]
    encap = signed["encap_content_info"]
    if encap["content_type"].native != "tst_info":
        raise TimestampError("Token TSA nie zawiera TSTInfo")
    return resp, signed, encap["content"].parsed


def parse_response(response: bytes, digest: bytes, nonce: int | None) -> Timestamp:
    """Sprawdza status, skrót i nonce. `nonce=None` – odpowiedź czytana później (nonce nie jest zapisywany)."""
    _, _, info = _load(response)
    imprint = info["message_imprint"]
    if imprint["hash_algorithm"]["algorithm"].native != "sha256" or imprint["hashed_message"].native != digest:
        raise TimestampError("Token TSA dotyczy innego skrótu niż wysłany (messageImprint)")
    if nonce is not None and info["nonce"].native != nonce:
        raise TimestampError("Token TSA ma inny nonce niż zapytanie – odpowiedź nie dotyczy tego zapytania")
    return Timestamp(response, info["gen_time"].native, _tsa_name(info), info["serial_number"].native)


def _tsa_name(info: tsp.TSTInfo) -> str | None:
    """Nazwa TSA z tokenu (GeneralName, zwykle nazwa wyróżniona certyfikatu); pole jest opcjonalne."""
    name = info["tsa"]
    if name.native is None:
        return None
    if name.name == "directory_name":
        return name.chosen.human_friendly
    return str(name.native)


def _signer_certificate(signed: cms.SignedData, signer: cms.SignerInfo) -> x509.Certificate:
    sid = signer["sid"]
    for choice in signed["certificates"] or []:
        if choice.name != "certificate":
            continue
        cert = choice.chosen
        if sid.name == "issuer_and_serial_number":
            if (cert.issuer == sid.chosen["issuer"]
                    and cert.serial_number == sid.chosen["serial_number"].native):
                return x509.load_der_x509_certificate(cert.dump())
        elif cert.key_identifier == sid.chosen.native:
            return x509.load_der_x509_certificate(cert.dump())
    raise TimestampError("Token TSA nie zawiera certyfikatu, którym go podpisano")


def _check_signature(cert: x509.Certificate, signer: cms.SignerInfo, data: bytes) -> None:
    algorithm = _HASHES.get(signer["digest_algorithm"]["algorithm"].native)
    if algorithm is None:
        raise TimestampError("Nieobsługiwany algorytm skrótu w podpisie tokenu")
    signature = signer["signature"].native
    key = cert.public_key()
    scheme = signer["signature_algorithm"].signature_algo
    try:
        if isinstance(key, rsa.RSAPublicKey):
            pad = (padding.PSS(mgf=padding.MGF1(algorithm()), salt_length=padding.PSS.AUTO)
                   if scheme == "rsassa_pss" else padding.PKCS1v15())
            key.verify(signature, data, pad, algorithm())
        elif isinstance(key, ec.EllipticCurvePublicKey):
            key.verify(signature, data, ec.ECDSA(algorithm()))
        else:
            raise TimestampError("Nieobsługiwany typ klucza certyfikatu TSA")
    except InvalidSignature:
        raise TimestampError("Podpis tokenu TSA jest nieprawidłowy") from None


def _check_trust(cert: x509.Certificate, trusted: list[x509.Certificate], at: datetime) -> None:
    try:
        usage = cert.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
    except x509.ExtensionNotFound:
        usage = []
    if ExtendedKeyUsageOID.TIME_STAMPING not in usage:
        raise TimestampError("Certyfikat podpisujący nie służy do znakowania czasem (brak EKU timeStamping)")
    if not cert.not_valid_before_utc <= at <= cert.not_valid_after_utc:
        raise TimestampError("Certyfikat TSA nie był ważny w chwili znacznika czasu")
    for anchor in trusted:
        if cert == anchor:
            return
        try:
            cert.verify_directly_issued_by(anchor)
            return
        except (ValueError, TypeError, InvalidSignature):
            continue
    raise TimestampError("Certyfikat TSA nie pochodzi od zaufanego urzędu (TSA_CERT_FILE)")


def verify(response: bytes, digest: bytes, trusted_pem: bytes, nonce: int | None = None) -> Timestamp:
    """Pełna weryfikacja tokenu: treść (skrót, nonce) i podpis certyfikatem zaufanego TSA."""
    timestamp = parse_response(response, digest, nonce)
    _, signed, _ = _load(response)
    signers = signed["signer_infos"]
    if len(signers) != 1:
        raise TimestampError("Token TSA musi mieć dokładnie jeden podpis")
    signer = signers[0]
    attrs = signer["signed_attrs"]
    if not attrs:
        raise TimestampError("Token TSA nie ma podpisanych atrybutów")
    values = {a["type"].native: a["values"][0] for a in attrs}
    if values.get("content_type") is None or values["content_type"].native != "tst_info":
        raise TimestampError("Podpisany typ treści tokenu nie jest TSTInfo")
    algorithm = _HASHES.get(signer["digest_algorithm"]["algorithm"].native)
    if algorithm is None:
        raise TimestampError("Nieobsługiwany algorytm skrótu w podpisie tokenu")
    content = signed["encap_content_info"]["content"].contents
    digester = hashes.Hash(algorithm())
    digester.update(content)
    if values.get("message_digest") is None or values["message_digest"].native != digester.finalize():
        raise TimestampError("Skrót TSTInfo nie zgadza się z podpisanym atrybutem messageDigest")

    cert = _signer_certificate(signed, signer)
    # Podpisuje się atrybuty zakodowane jako SET OF (znacznik 0x31), a nie z niejawnym znacznikiem [0].
    _check_signature(cert, signer, b"\x31" + attrs.dump()[1:])
    try:
        trusted = x509.load_pem_x509_certificates(trusted_pem)
    except ValueError:
        raise TimestampError("Plik certyfikatów TSA (TSA_CERT_FILE) jest nieczytelny") from None
    _check_trust(cert, trusted, timestamp.gen_time)
    return timestamp
