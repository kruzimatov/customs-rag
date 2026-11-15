"""Standard errors for eval scores: clustered by golden group, and paired between two runs (Miller, arXiv 2411.00640).

Items of one group share a seed, so they are not independent; the error bar is computed over group sums.
"""
import math
from collections import defaultdict

from pydantic import BaseModel

Z95 = 1.96  # normal quantile of a 95% interval


class Estimate(BaseModel):
    n: int
    groups: int
    mean: float
    se: float

    @property
    def ci(self) -> tuple[float, float]:
        return self.mean - Z95 * self.se, self.mean + Z95 * self.se

    def __str__(self) -> str:
        low, high = self.ci
        return f"{self.mean:.3f} ±{self.se:.3f} (95% CI {low:.3f} to {high:.3f}; n={self.n}, {self.groups} groups)"


def estimate(values: list[float], groups: list[str]) -> Estimate:
    """Mean of per-item values with a standard error clustered by group."""
    n = len(values)
    mean = sum(values) / n
    sums: dict[str, float] = defaultdict(float)
    for value, group in zip(values, groups, strict=True):
        sums[group] += value - mean
    return Estimate(n=n, groups=len(sums), mean=mean, se=math.sqrt(sum(s * s for s in sums.values())) / n)


def paired(a: list[float], b: list[float], groups: list[str]) -> Estimate:
    """Difference a - b on the same items; a real change has a 95% interval that excludes 0."""
    return estimate([x - y for x, y in zip(a, b, strict=True)], groups)
