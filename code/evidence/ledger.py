from dataclasses import dataclass
from typing import Dict, List, Set, Tuple


@dataclass(frozen=True)
class EvidenceReference:
    source_id: str
    detail: str


class EvidenceLedger:
    def __init__(self) -> None:
        self._references: List[EvidenceReference] = []
        self._seen: Set[Tuple[str, str]] = set()

    @property
    def references(self) -> Tuple[EvidenceReference, ...]:
        return tuple(self._references)

    def add(self, source_id: str, detail: str) -> None:
        normalized_source = source_id.strip()
        normalized_detail = detail.strip()
        if not normalized_source:
            raise ValueError("source_id must not be empty")
        if not normalized_detail:
            raise ValueError("evidence detail must not be empty")

        reference = (normalized_source, normalized_detail)
        if reference in self._seen:
            return
        self._seen.add(reference)
        self._references.append(
            EvidenceReference(
                source_id=normalized_source,
                detail=normalized_detail,
            )
        )

    def to_output_objects(self) -> List[Dict[str, str]]:
        return [
            {"source_id": reference.source_id, "detail": reference.detail}
            for reference in self._references
        ]
