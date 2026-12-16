"""Testowy urząd znacznika czasu (TSA) bez sieci: własny CA, certyfikat TSA i podpisane odpowiedzi RFC 3161.

Pozwala sprawdzić weryfikację na prawdziwych strukturach CMS, także z celowo zepsutymi odpowiedziami
(inny skrót, inny nonce, odmowa, obcy certyfikat, uszkodzony podpis).
"""
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from asn1crypto import algos, cms, core, tsp
from asn1crypto import x509 as asn1_x509
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from app.audit.timestamp import TimeStampResp


def _name(common_name: str) -> x509.Name:
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, common_name),
                      x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Testowy TSA")])


def _certificate(subject: str, key, issuer_name: x509.Name, issuer_key, *, ca: bool, tsa: bool) -> x509.Certificate:
    now = datetime.now(timezone.utc)
    builder = (x509.CertificateBuilder().subject_name(_name(subject)).issuer_name(issuer_name)
               .public_key(key.public_key()).serial_number(x509.random_serial_number())
               .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=365))
               .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True)
               .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False))
    if tsa:
        builder = builder.add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.TIME_STAMPING]), critical=True)
    return builder.sign(issuer_key, hashes.SHA256())


@dataclass
class FakeTsa:
    ca_key: ec.EllipticCurvePrivateKey = field(default_factory=lambda: ec.generate_private_key(ec.SECP256R1()))
    tsa_key: ec.EllipticCurvePrivateKey = field(default_factory=lambda: ec.generate_private_key(ec.SECP256R1()))
    eku: bool = True
    serial: int = 1

    def __post_init__(self) -> None:
        self.ca_cert = _certificate("Testowy CA", self.ca_key, _name("Testowy CA"), self.ca_key, ca=True, tsa=False)
        self.tsa_cert = _certificate("Testowy TSA", self.tsa_key, self.ca_cert.subject, self.ca_key,
                                     ca=False, tsa=self.eku)

    @property
    def trusted_pem(self) -> bytes:
        """Zawartość pliku TSA_CERT_FILE: certyfikat CA, od którego pochodzi certyfikat TSA."""
        return self.ca_cert.public_bytes(serialization.Encoding.PEM)

    def respond(self, request: bytes, *, digest: bytes | None = None, nonce: int | None = None,
                status: str = "granted", break_signature: bool = False, gen_time: datetime | None = None) -> bytes:
        """Odpowiedź TSA na zapytanie; argumenty pozwalają zepsuć wybrany element."""
        req = tsp.TimeStampReq.load(request)
        if status not in ("granted", "granted_with_mods"):
            return TimeStampResp({"status": {"status": status, "status_string": ["Testowa odmowa"]}}).dump()
        imprint = req["message_imprint"]
        info = tsp.TSTInfo({
            "version": "v1",
            "policy": "1.3.6.1.4.1.99999.1",
            "message_imprint": {"hash_algorithm": {"algorithm": "sha256"},
                                "hashed_message": digest if digest is not None else imprint["hashed_message"].native},
            "serial_number": self.serial,
            "gen_time": gen_time or datetime.now(timezone.utc).replace(microsecond=0),
            "nonce": nonce if nonce is not None else req["nonce"].native,
            "tsa": asn1_x509.GeneralName({"directory_name": asn1_x509.Name.build({"common_name": "Testowy TSA"})}),
        })
        self.serial += 1
        content = info.dump()
        signed_attrs = cms.CMSAttributes([
            cms.CMSAttribute({"type": "content_type", "values": ["tst_info"]}),
            cms.CMSAttribute({"type": "message_digest", "values": [hashlib.sha256(content).digest()]}),
        ])
        signature = self.tsa_key.sign(b"\x31" + signed_attrs.dump()[1:], ec.ECDSA(hashes.SHA256()))
        if break_signature:
            signature = signature[:-1] + bytes([signature[-1] ^ 1])
        cert = asn1_x509.Certificate.load(self.tsa_cert.public_bytes(serialization.Encoding.DER))
        signer = cms.SignerInfo({
            "version": "v1",
            "sid": cms.SignerIdentifier({"issuer_and_serial_number": {
                "issuer": cert.issuer, "serial_number": cert.serial_number}}),
            "digest_algorithm": algos.DigestAlgorithm({"algorithm": "sha256"}),
            "signed_attrs": signed_attrs,
            "signature_algorithm": algos.SignedDigestAlgorithm({"algorithm": "sha256_ecdsa"}),
            "signature": signature,
        })
        signed = cms.SignedData({
            "version": "v3",
            "digest_algorithms": [algos.DigestAlgorithm({"algorithm": "sha256"})],
            "encap_content_info": {"content_type": "tst_info", "content": core.ParsableOctetString(content)},
            "certificates": [cert],
            "signer_infos": [signer],
        })
        token = cms.ContentInfo({"content_type": "signed_data", "content": signed})
        return TimeStampResp({"status": {"status": status}, "time_stamp_token": token}).dump()
