"""utils.scope.resolve_scope_ref — the shared scope-ref grammar
(prefixed/bare uuid → builtin alias → Scope label → None).

Tested against a temp core db shaped like Core's entity table (the same
shape the api runtime and the sessions importer resolve against)."""

import json
import sqlite3

from utils.scope import BUILTIN_ALIASES, resolve_scope_ref

HOUSEHOLD_UUID = "e2e0f47a-1111-4111-8111-111111111111"


def core_conn(tmp_path):
    conn = sqlite3.connect(tmp_path / "core.db")
    conn.row_factory = sqlite3.Row  # name-based row access, like Core
    conn.execute("CREATE TABLE entity (uuid TEXT PRIMARY KEY, type TEXT, data TEXT)")
    conn.execute(
        "INSERT INTO entity VALUES (?, 'Scope', ?)",
        (HOUSEHOLD_UUID, json.dumps({"label": "Household"})),
    )
    conn.commit()
    return conn


def test_resolves_prefixed_and_bare_uuid(tmp_path):
    conn = core_conn(tmp_path)
    # Core stores PLAIN uuids (prefixes are boundary-only) — the resolver
    # returns the stored form whichever way the ref was written.
    assert resolve_scope_ref(conn, "core_" + HOUSEHOLD_UUID) == HOUSEHOLD_UUID
    assert resolve_scope_ref(conn, HOUSEHOLD_UUID) == HOUSEHOLD_UUID


def test_resolves_exact_label_not_case_folded(tmp_path):
    conn = core_conn(tmp_path)
    assert resolve_scope_ref(conn, "Household") == HOUSEHOLD_UUID
    assert resolve_scope_ref(conn, "household") is None


def test_builtin_aliases_map_to_labels(tmp_path):
    conn = core_conn(tmp_path)
    conn.execute(
        "INSERT INTO entity VALUES (?, 'Scope', ?)",
        ("e2e0f47a-2222-4222-8222-222222222222", json.dumps({"label": "Personal"})),
    )
    conn.execute(
        "INSERT INTO entity VALUES (?, 'Scope', ?)",
        ("e2e0f47a-3333-4333-8333-333333333333", json.dumps({"label": "Triage / Untrusted"})),
    )
    conn.commit()
    assert BUILTIN_ALIASES == {"triage": "Triage / Untrusted", "personal": "Personal"}
    assert resolve_scope_ref(conn, "personal").endswith("2222")
    assert resolve_scope_ref(conn, "triage").endswith("3333")


def test_unknown_ref_returns_none_silently_without_logger(tmp_path):
    conn = core_conn(tmp_path)
    assert resolve_scope_ref(conn, "nope") is None


def test_unknown_ref_warns_when_logger_given(tmp_path, caplog):
    conn = core_conn(tmp_path)
    assert resolve_scope_ref(conn, "nope", logger=__import__("logging").getLogger("t"), context="session e2e") is None
    assert "nope" in caplog.text and "session e2e" in caplog.text
