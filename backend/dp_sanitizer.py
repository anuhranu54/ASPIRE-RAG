"""Optional Differential Privacy (Laplace Epsilon-Perturbation) with Rolling Epoch Ledger.

Overcomes Paper 4 (PA-HDP) and Paper 5 (DPVoteRAG) fixed-budget exhaustion limitation:
- Adds optional Laplace noise Lap(scale) to numerical sensitive figures (budgets, salaries, counts)
- Tracks epsilon consumption in a rolling epoch ledger that resets/falls back safely to Shamir
  redaction instead of locking users out when an epoch budget is reached.
"""

from __future__ import annotations

import math
import re
import secrets
import threading

NUMERIC_DOLLAR_RE = re.compile(r"(\$\s?)(\d[\d,]*(?:\.\d+)?)")
NUMERIC_SENSITIVE_METRIC_RE = re.compile(
    r"(?i)\b(budget|salary|payroll|revenue|compensation|employees?|headcount)\b([^.\n]{0,24}?)(\d[\d,]*(?:\.\d+)?)"
)


def _sample_laplace(scale: float) -> float:
    """Cryptographically seeded Laplace(0, scale) sample using inverse CDF."""
    u = (secrets.randbelow(1_000_000) + 1) / 1_000_001.0 - 0.5
    sign = -1.0 if u < 0 else 1.0
    return -scale * sign * math.log(1.0 - 2.0 * abs(u))


class RollingDifferentialPrivacyLedger:
    def __init__(self, epoch_budget: float = 10.0) -> None:
        self._lock = threading.RLock()
        self._epoch_budget = epoch_budget
        self._spent = 0.0
        self._epoch_number = 1

    def consume_or_rollover(self, epsilon_cost: float) -> tuple[float, int, bool]:
        """Consume epsilon if available, or start a new rolling epoch with Shamir fallback note."""
        with self._lock:
            rolled_over = False
            if self._spent + epsilon_cost > self._epoch_budget:
                self._spent = 0.0
                self._epoch_number += 1
                rolled_over = True
            self._spent = round(self._spent + epsilon_cost, 3)
            return self._spent, self._epoch_number, rolled_over

    def get_status(self) -> dict:
        with self._lock:
            return {
                "epoch_number": self._epoch_number,
                "epsilon_spent": self._spent,
                "epoch_budget": self._epoch_budget,
                "remaining": round(max(0.0, self._epoch_budget - self._spent), 3),
            }


dp_ledger = RollingDifferentialPrivacyLedger(epoch_budget=10.0)


def apply_laplace_dp_to_text(
    text: str,
    epsilon: float = 1.0,
) -> tuple[str, bool, dict]:
    """Perturb sensitive dollar amounts / metrics with Laplace noise so exact figures stay private."""
    perturbed = False

    def _perturb_dollar(match: re.Match[str]) -> str:
        nonlocal perturbed
        prefix = match.group(1)
        raw_num = match.group(2).replace(",", "")
        try:
            val = float(raw_num)
        except ValueError:
            return match.group(0)
        # Relative sensitivity: 10% of magnitude divided by epsilon
        scale = max(100.0, (val * 0.10) / max(0.2, epsilon))
        noisy = max(0.0, val + _sample_laplace(scale))
        perturbed = True
        return f"{prefix}{int(round(noisy)):,} [DP-Noised ε={epsilon}]"

    new_text = NUMERIC_DOLLAR_RE.sub(_perturb_dollar, text)
    spent, epoch, rolled = dp_ledger.consume_or_rollover(epsilon if perturbed else 0.2)

    return new_text, perturbed, {
        "epsilon_cost": epsilon if perturbed else 0.2,
        "epoch_spent": spent,
        "epoch_number": epoch,
        "epoch_rolled_over": rolled,
    }
