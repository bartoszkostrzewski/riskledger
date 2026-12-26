"""Znaczniki czasu RFC 3161: zapytanie, odczyt odpowiedzi i weryfikacja podpisu (testowy TSA, bez sieci)."""
import hashlib

import pytest
from asn1crypto import tsp

from app.audit import timestamp
from tests.tsa_fake import FakeTsa

DIGEST = hashlib.sha256(b"stan lancucha").digest()


@pytest.fixture(scope="module")
def tsa():
    return FakeTsa()


def test_request_carries_only_the_digest_and_nonce():
    req = tsp.TimeStampReq.load(timestamp.build_request(DIGEST, 1234))
    assert req["message_imprint"]["hashed_message"].native == DIGEST
    assert req["message_imprint"]["hash_algorithm"]["algorithm"].native == "sha256"
    assert req["nonce"].native == 1234 and req["cert_req"].native is True
    with pytest.raises(ValueError):
        timestamp.build_request(b"za-krotki", 1)


def test_valid_response_is_verified(tsa):
    nonce = timestamp.new_nonce()
    response = tsa.respond(timestamp.build_request(DIGEST, nonce))
    ts = timestamp.verify(response, DIGEST, tsa.trusted_pem, nonce)
    assert ts.response == response and ts.gen_time.tzinfo is not None
    assert "Testowy TSA" in ts.tsa_name and ts.serial_number >= 1
    # Później (bez zapisanego nonce) token nadal da się sprawdzić.
    assert timestamp.verify(response, DIGEST, tsa.trusted_pem).gen_time == ts.gen_time


@pytest.mark.parametrize(("changes", "fragment"), [
    ({"digest": hashlib.sha256(b"inny stan").digest()}, "innego skrótu"),
    ({"nonce": 1}, "nonce"),
    ({"status": "rejection"}, "odmówił"),
    ({"break_signature": True}, "Podpis"),
])
def test_bad_responses_are_rejected(tsa, changes, fragment):
    request = timestamp.build_request(DIGEST, 777)
    with pytest.raises(timestamp.TimestampError, match=fragment):
        timestamp.verify(tsa.respond(request, **changes), DIGEST, tsa.trusted_pem, 777)


def test_token_for_other_digest_does_not_confirm_ours(tsa):
    """Prawdziwy token, ale wydany dla innego stanu łańcucha – nie potwierdza naszego skrótu."""
    other = hashlib.sha256(b"inny stan").digest()
    response = tsa.respond(timestamp.build_request(other, 5))
    with pytest.raises(timestamp.TimestampError, match="innego skrótu"):
        timestamp.verify(response, DIGEST, tsa.trusted_pem)


def test_untrusted_tsa_is_rejected(tsa):
    response = FakeTsa().respond(timestamp.build_request(DIGEST, 9))   # inny CA
    with pytest.raises(timestamp.TimestampError, match="zaufanego"):
        timestamp.verify(response, DIGEST, tsa.trusted_pem)


def test_certificate_without_time_stamping_usage_is_rejected():
    tsa = FakeTsa(eku=False)
    response = tsa.respond(timestamp.build_request(DIGEST, 9))
    with pytest.raises(timestamp.TimestampError, match="timeStamping"):
        timestamp.verify(response, DIGEST, tsa.trusted_pem)


def test_garbage_and_bad_trust_file():
    with pytest.raises(timestamp.TimestampError):
        timestamp.parse_response(b"to nie jest DER", DIGEST, None)
    response = FakeTsa().respond(timestamp.build_request(DIGEST, 9))
    with pytest.raises(timestamp.TimestampError, match="TSA_CERT_FILE"):
        timestamp.verify(response, DIGEST, b"nie PEM")
