"""Production freeze pointer for the CPU-only state-dict diagnostic.

This file is intentionally outside the proposal-bound diagnostic tool so a
later, separately reviewed activation can be frozen without changing the tool
identity recorded in the proposal.  The production value remains unset until
A approves an exact activation and a later production-freeze commit.
"""

FROZEN_DIAGNOSTIC_ACTIVATION_SHA256: str | None = None
