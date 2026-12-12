import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Dict, Iterable, List, Tuple, Union

from data_access.ab_test_accessor import ABTestRecord, ab_test_from_row
from data_access.ad_catalog_accessor import AdRecord, load_ads_for_campaign
from data_access.ad_limits_accessor import AdLimitRecord, ad_limit_from_row
from data_access.brief_loader import CampaignBrief, load_campaign_brief
from data_access.delivery_accessor import DeliveryRecord, delivery_from_row
from data_access.outcome_accessor import OutcomeReport, outcome_from_row
from data_access.request_loader import RequestRecord
from data_access.scope_accessor import ScopeRecord, load_scopes_for_case
from data_access.secondary_accessor import SecondaryReport, secondary_from_row
from data_access.video_segment_accessor import VideoSegmentRecord, video_segment_from_row
from evidence.cutoff import validate_as_of
from evidence.ledger import EvidenceLedger, EvidenceReference

if TYPE_CHECKING:
    from agent.peer_evidence import PeerEvidence


DEFAULT_DATASET_DIR = Path(__file__).resolve().parents[2] / "dataset"


def readonly_uri(path: Path) -> str:
    return path.resolve().as_uri() + "?mode=ro"


@dataclass(frozen=True)
class CaseEvidence:
    request: RequestRecord
    brief: CampaignBrief
    scopes: Tuple[ScopeRecord, ...]
    ads: Tuple[AdRecord, ...]
    deliveries: Tuple[DeliveryRecord, ...]
    outcomes: Tuple[OutcomeReport, ...]
    secondary_reports: Tuple[SecondaryReport, ...]
    limits: Tuple[AdLimitRecord, ...]
    comparisons: Tuple[ABTestRecord, ...]
    video_segments: Tuple[VideoSegmentRecord, ...]


def load_case_evidence(
    request: RequestRecord, dataset_dir: Union[str, Path] = DEFAULT_DATASET_DIR
) -> CaseEvidence:
    """Load case-local evidence in batches, retaining only records visible at cutoff."""
    validate_as_of(request.as_of)
    root = Path(dataset_dir)
    brief = load_campaign_brief(request.campaign_id, root / "campaign_briefs")
    scopes = tuple(load_scopes_for_case(request.case_id, root / "case_scopes.sqlite"))
    ads = tuple(load_ads_for_campaign(request.campaign_id, root / "ads.sqlite"))
    cutoff = request.as_of.isoformat()

    with closing(sqlite3.connect(readonly_uri(root / "case_scopes.sqlite"), uri=True)) as db:
        db.row_factory = sqlite3.Row
        for alias, filename in (
            ("delivery_db", "delivery_report.sqlite"),
            ("outcome_db", "outcome_reports.sqlite"),
            ("secondary_db", "secondary_reports.sqlite"),
            ("limits_db", "ad_limits.sqlite"),
            ("comparison_db", "ab_tests.sqlite"),
            ("video_db", "video_segment_metrics.sqlite"),
        ):
            db.execute("ATTACH DATABASE ? AS " + alias, (readonly_uri(root / filename),))

        deliveries = tuple(
            delivery_from_row(row)
            for row in db.execute(
                """
                SELECT d.* FROM delivery_db.delivery_report AS d
                JOIN main.case_scopes AS s ON s.scope_id = d.scope_id
                WHERE s.case_id = ? AND d.delivery_date <= ?
                ORDER BY d.delivery_id
                """,
                (request.case_id, cutoff),
            )
        )
        outcomes = tuple(
            outcome_from_row(row, request.as_of)
            for row in db.execute(
                """
                SELECT o.* FROM outcome_db.outcome_reports AS o
                JOIN delivery_db.delivery_report AS d ON d.delivery_id = o.delivery_id
                JOIN main.case_scopes AS s ON s.scope_id = d.scope_id
                WHERE s.case_id = ? AND d.delivery_date <= ? AND o.reported_on <= ?
                ORDER BY o.delivery_id, o.reported_on, o.report_id
                """,
                (request.case_id, cutoff, cutoff),
            )
        )
        secondary = tuple(
            secondary_from_row(row, request.as_of)
            for row in db.execute(
                """
                SELECT r.* FROM secondary_db.secondary_reports AS r
                JOIN delivery_db.delivery_report AS d ON d.delivery_id = r.delivery_id
                JOIN main.case_scopes AS s ON s.scope_id = d.scope_id
                WHERE s.case_id = ? AND d.delivery_date <= ? AND r.reported_on <= ?
                ORDER BY r.delivery_id, r.reported_on, r.report_id
                """,
                (request.case_id, cutoff, cutoff),
            )
        )
        limits = tuple(
            ad_limit_from_row(row)
            for row in db.execute(
                """
                SELECT l.* FROM limits_db.ad_limits AS l
                JOIN main.case_scopes AS s ON s.scope_id = l.scope_id
                WHERE s.case_id = ? AND l.effective_on <= ? AND l.reported_on <= ?
                ORDER BY l.scope_id, l.ad_id, l.effective_on, l.reported_on, l.limit_id
                """,
                (request.case_id, cutoff, cutoff),
            )
        )
        comparisons = tuple(
            ab_test_from_row(row)
            for row in db.execute(
                """
                SELECT a.* FROM comparison_db.ab_tests AS a
                JOIN delivery_db.delivery_report AS d ON d.delivery_id = a.delivery_id
                JOIN main.case_scopes AS s ON s.scope_id = d.scope_id
                WHERE s.case_id = ? AND d.delivery_date <= ? AND a.reported_on <= ?
                ORDER BY a.comparison_id, a.arm_id, a.delivery_id
                """,
                (request.case_id, cutoff, cutoff),
            )
        )
        segments = tuple(
            video_segment_from_row(row)
            for row in db.execute(
                """
                SELECT v.* FROM video_db.video_segment_metrics AS v
                JOIN delivery_db.delivery_report AS d ON d.delivery_id = v.delivery_id
                JOIN main.case_scopes AS s ON s.scope_id = d.scope_id
                WHERE s.case_id = ? AND d.delivery_date <= ? AND v.reported_on <= ?
                ORDER BY v.delivery_id, v.segment_start_ms, v.segment_report_id
                """,
                (request.case_id, cutoff, cutoff),
            )
        )

    return CaseEvidence(
        request, brief, scopes, ads, deliveries, outcomes, secondary,
        limits, comparisons, segments,
    )


class CaseEvidenceTools:
    """Track claims only against evidence returned for this case and cutoff."""

    def __init__(self, evidence: CaseEvidence) -> None:
        self.evidence = evidence
        self._ledger = EvidenceLedger()
        self._source_ids = (
            {evidence.request.case_id, evidence.brief.campaign_id}
            | {item.scope_id for item in evidence.scopes}
            | {item.ad_id for item in evidence.ads}
            | {item.delivery_id for item in evidence.deliveries}
            | {item.report_id for item in evidence.outcomes}
            | {item.report_id for item in evidence.secondary_reports}
            | {item.limit_id for item in evidence.limits}
            | {item.comparison_id for item in evidence.comparisons}
            | {item.segment_report_id for item in evidence.video_segments}
        )

    def cite(self, source_id: str, detail: str) -> None:
        self.cite_many((EvidenceReference(source_id, detail),))

    def cite_many(self, references: Iterable[EvidenceReference]) -> None:
        references = tuple(references)
        for reference in references:
            if (
                not isinstance(reference.source_id, str)
                or reference.source_id.strip() not in self._source_ids
            ):
                raise ValueError("source_id was not retrieved for this case and cutoff")
            if not isinstance(reference.detail, str) or not reference.detail.strip():
                raise ValueError("evidence detail must not be empty")
        for reference in references:
            self._ledger.add(reference.source_id, reference.detail)

    def include_peer_evidence(self, peer: "PeerEvidence") -> None:
        if peer.request != self.evidence.request:
            raise ValueError("peer evidence must be loaded for the same request and cutoff")
        self._source_ids.update(item.ad_id for item in peer.ads)
        self._source_ids.update(item.scope_id for item in peer.scopes)
        self._source_ids.update(item.delivery_id for item in peer.deliveries)
        self._source_ids.update(item.report_id for item in peer.outcomes)
        self._source_ids.update(item.report_id for item in peer.secondary_reports)

    def evidence_refs(self) -> List[Dict[str, str]]:
        return self._ledger.to_output_objects()
