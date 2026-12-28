"""utils.secret API-key format (api#113).

generate_api_key embeds the key id when given one
(mg_sk_agent_<key_id hex, no dashes>_<secret>); the default output
stays the legacy 76-char shape (transitional — rotation re-mints
legacy keys onto the embedded-id format lazily). parse_api_key_id is
the round-trip: it returns the hyphenated uuid embedded in an
id-embedded key and None for any other shape.
"""

import re

from utils import secret

LEGACY_SHAPE = re.compile(r"^mg_sk_agent_[0-9a-f]{64}$")
EMBEDDED_SHAPE = re.compile(r"^mg_sk_agent_[0-9a-f]{32}_[0-9a-f]{64}$")
KEY_ID = "550e8400-e29b-41d4-a716-446655440000"
KEY_ID_HEX = "550e8400e29b41d4a716446655440000"


def test_legacy_default_output_unchanged():
    key = secret.generate_api_key()
    assert LEGACY_SHAPE.match(key)
    assert len(key) == secret.API_KEY_LENGTH  # 76


def test_embedded_format_shape():
    key = secret.generate_api_key(key_id=KEY_ID)
    assert EMBEDDED_SHAPE.match(key)
    assert len(key) == 109
    assert KEY_ID_HEX in key


def test_embedded_secrets_are_unique():
    assert secret.generate_api_key(key_id=KEY_ID) != secret.generate_api_key(key_id=KEY_ID)


def test_parse_round_trip():
    key = secret.generate_api_key(key_id=KEY_ID)
    assert secret.parse_api_key_id(key) == KEY_ID


def test_parse_accepts_hyphenated_id_segment_too():
    # Mint is always hyphenless; parse stays liberal about the id
    # segment's dash placement so a hand-hyphenated key still routes.
    key = f"mg_sk_agent_{KEY_ID}_{'a' * 64}"
    assert secret.parse_api_key_id(key) == KEY_ID


def test_parse_legacy_key_is_none():
    assert secret.parse_api_key_id(secret.generate_api_key()) is None


def test_parse_garbage_is_none():
    assert secret.parse_api_key_id("") is None
    assert secret.parse_api_key_id("not-a-key") is None


def test_parse_rejects_short_secret_segment():
    key = f"mg_sk_agent_{KEY_ID_HEX}_{'a' * 63}"
    assert secret.parse_api_key_id(key) is None


def test_parse_rejects_non_hex_id_segment():
    key = f"mg_sk_agent_{'g' * 32}_{'a' * 64}"
    assert secret.parse_api_key_id(key) is None
