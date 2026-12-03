"""Scope-ref resolution — the ONE grammar for turning a scope reference
(uuid / builtin alias / Scope label) into a Scope entity uuid.

Heal 2026-11-29: the sessions importer carried a verbatim mirror of the
api runtime's policy resolver; mirrors drift silently, and a divergence
here would mislabel session facts (or drop a future builtin alias in the
drain). Both lanes now delegate here:

- api/api/provider_runtime.py ``_make_scope_resolver`` (policy path,
  RFC-011 §4.8 — per-run cache over get_core)
- providers/sessions-importer ``_resolve_scope_uuid`` (manifest.scope →
  metadata.scopes, SG-7 provider-wins)

Grammar (RFC-011 §4.1): core_-prefixed or bare uuid → builtin alias
(triage/personal) → Scope label (exact match). Unknown → None; the miss
warning text is the caller's choice (lanes want different messages).

Row access is by name: pass the Core connection's ``_conn``
(row_factory = sqlite3.Row).
"""

from __future__ import annotations

import json
import logging
import sqlite3

from utils import uid

logger = logging.getLogger(__name__)

# "Personal" (renamed from "Private", 2026-11-19) — clean break, no
# legacy alias: policies still naming "private" fail loudly at resolution
# instead of silently relabeling.
BUILTIN_ALIASES = {"triage": "Triage / Untrusted", "personal": "Personal"}


def resolve_scope_ref(
    conn: sqlite3.Connection, ref: str, *, logger: logging.Logger | None = None,
    context: str = "",
) -> str | None:
    """Resolve ``ref`` (uuid / builtin alias / Scope label) to a Scope
    uuid, or None when nothing matches. ``context`` enriches the miss
    warning; ``logger=None`` keeps the resolver silent (callers with
    lane-specific messages log their own)."""
    plain = uid.strip_prefix(ref)
    label = BUILTIN_ALIASES.get(ref, ref)
    row = conn.execute(
        "SELECT uuid FROM entity WHERE uuid IN (?, ?) AND type = 'Scope'",
        (plain, uid.add_core_prefix(plain)),
    ).fetchone()
    if row is None:
        row = conn.execute(
            "SELECT uuid FROM entity WHERE type = 'Scope' "
            "AND json_extract(data, '$.label') = ?",
            (label,),
        ).fetchone()
    uuid_val = row["uuid"] if row else None
    if uuid_val is None and logger is not None:
        logger.warning(
            "scope reference %r unresolved%s — item left unscoped",
            ref, f" ({context})" if context else "",
        )
    return uuid_val


def normalized_scope_set(raw) -> frozenset[str]:
    """Normalize a scopes value (list, JSON-encoded list, or None) to a frozenset
    of scope UUID strings for order-insensitive within-scope comparisons."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (ValueError, TypeError):
            return frozenset()
    if not isinstance(raw, list):
        return frozenset()
    return frozenset(s for s in raw if isinstance(s, str))

