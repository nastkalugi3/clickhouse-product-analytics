"""Small statistical helpers with uncertainty for every estimate."""

import math

import numpy as np

SEED = 42


def newcombe_diff(x1: int, n1: int, x0: int, n0: int, z: float = 1.96) -> tuple[float, ...]:
    """Difference of two shares (p1 - p0) with a Newcombe-Wilson 95% interval."""

    def wilson(x: int, n: int) -> tuple[float, float, float]:
        p = x / n
        centre = p + z**2 / (2 * n)
        half = z * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2))
        return p, (centre - half) / (1 + z**2 / n), (centre + half) / (1 + z**2 / n)

    p1, low1, high1 = wilson(x1, n1)
    p0, low0, high0 = wilson(x0, n0)
    diff = p1 - p0
    low = diff - math.sqrt((p1 - low1) ** 2 + (high0 - p0) ** 2)
    high = diff + math.sqrt((high1 - p1) ** 2 + (p0 - low0) ** 2)
    return diff, low, high


def bootstrap_change(
    before: np.ndarray, after: np.ndarray, n_boot: int = 2000, seed: int = SEED
) -> tuple[float, ...]:
    """Relative change of a total with a 95% Poisson-bootstrap interval.

    `before` and `after` hold revenue per user for the same users in the same order. Users are
    resampled, not purchases, because purchases of one person are not independent.
    """
    if before.shape != after.shape:
        raise ValueError("before and after must describe the same users")
    rng = np.random.default_rng(seed)
    changes = np.empty(n_boot)
    for i in range(n_boot):
        weights = rng.poisson(1.0, before.size)
        changes[i] = (weights @ after) / (weights @ before) - 1
    low, high = np.quantile(changes, [0.025, 0.975])
    return after.sum() / before.sum() - 1, float(low), float(high)
