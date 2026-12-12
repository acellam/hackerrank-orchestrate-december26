from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class BenchmarkContext:
    goal: str
    audience: str
    measurement_window_days: int

    def __post_init__(self) -> None:
        if not isinstance(self.goal, str) or not self.goal.strip():
            raise ValueError("goal must not be empty")
        if not isinstance(self.audience, str) or not self.audience.strip():
            raise ValueError("audience must not be empty")
        if (
            isinstance(self.measurement_window_days, bool)
            or not isinstance(self.measurement_window_days, int)
            or self.measurement_window_days <= 0
        ):
            raise ValueError("measurement_window_days must be a positive integer")


@dataclass(frozen=True)
class PeerBenchmarkAssessment:
    allowed: bool
    mismatches: Tuple[str, ...]


def _normalize_description(value: str) -> str:
    return " ".join(value.split()).casefold()


def assess_peer_benchmark(
    client: BenchmarkContext, peer: BenchmarkContext
) -> PeerBenchmarkAssessment:
    mismatches = []
    if _normalize_description(client.goal) != _normalize_description(peer.goal):
        mismatches.append("goal")
    if _normalize_description(client.audience) != _normalize_description(
        peer.audience
    ):
        mismatches.append("audience")
    if client.measurement_window_days != peer.measurement_window_days:
        mismatches.append("measurement_window")

    return PeerBenchmarkAssessment(
        allowed=not mismatches,
        mismatches=tuple(mismatches),
    )
