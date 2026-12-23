"""Runs the two alternate-line universes of the edge audit under the locked code (docs/edge_audit/amendments.md).

    python scripts/edge_wide.py v2

With so few alternate lines, no model has enough earlier results to be blended with the market, and edge_run.run stops when it asks for the bets of zero
blended models. This hands it an empty list there. Nothing else differs from `edge_run.py run`."""
from __future__ import annotations

import sys

import edge_run as ER

locked_bets = ER.bets


def bets(u, only: tuple = ()):
    yield from locked_bets(u, only) if u.names else ()


if __name__ == "__main__":
    ER.bets = bets
    for name in ("old_wide", "2026_wide"):
        ER.run(sys.argv[1], name)
