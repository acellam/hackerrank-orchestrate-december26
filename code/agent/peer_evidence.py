import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple, Union

from agent.tools import CaseEvidence, DEFAULT_DATASET_DIR, readonly_uri
from data_access.ad_catalog_accessor import AdRecord, load_ads_for_campaign
from data_access.delivery_accessor import DeliveryRecord, delivery_from_row
from data_access.outcome_accessor import OutcomeReport, outcome_from_row
from data_access.request_loader import RequestRecord
from data_access.secondary_accessor import SecondaryReport, secondary_from_row
from evidence.cutoff import validate_as_of
from evidence.peer_benchmark import BenchmarkContext, assess_peer_benchmark


@dataclass(frozen=True)
class PeerScope:
    scope_id: str
    country: str
    region: Optional[str]
    audience: str
    platform: str
    channel: str
    device: Optional[str]
    os: Optional[str]
    language: Optional[str]
    age_band: Optional[str]


@dataclass(frozen=True)
class PeerEvidence:
    request: RequestRecord
    ads: Tuple[AdRecord, ...]
    scopes: Tuple[PeerScope, ...]
    deliveries: Tuple[DeliveryRecord, ...]
    outcomes: Tuple[OutcomeReport, ...]
    secondary_reports: Tuple[SecondaryReport, ...]


@dataclass(frozen=True)
class SecondaryBenchmarkAssessment:
    allowed: bool
    reasons: Tuple[str, ...]
    source_ids: Tuple[str, ...]


def load_peer_evidence(
    request: RequestRecord, dataset_dir: Union[str, Path] = DEFAULT_DATASET_DIR
) -> PeerEvidence:
    """Retrieve peer records for inspection, not as preapproved benchmarks."""
    validate_as_of(request.as_of)
    root = Path(dataset_dir)
    ads = tuple(
        ad for ad in load_ads_for_campaign(request.campaign_id, root / "ads.sqlite")
        if ad.ad_source == "peer"
    )
    cutoff = request.as_of.isoformat()
    with closing(sqlite3.connect(readonly_uri(root / "case_scopes.sqlite"), uri=True)) as db:
        db.row_factory = sqlite3.Row
        for alias, filename in (
            ("ads_db", "ads.sqlite"),
            ("delivery_db", "delivery_report.sqlite"),
            ("outcome_db", "outcome_reports.sqlite"),
            ("secondary_db", "secondary_reports.sqlite"),
        ):
            db.execute("ATTACH DATABASE ? AS " + alias, (readonly_uri(root / filename),))

        base = """
            FROM delivery_db.delivery_report AS d
            JOIN main.case_scopes AS s ON s.scope_id = d.scope_id
            JOIN ads_db.ads AS a ON a.ad_id = d.ad_id
        """
        condition = """
            WHERE s.case_id IS NULL AND a.ad_source = 'peer'
              AND a.campaign_id = ? AND d.delivery_date <= ?
        """
        params = (request.campaign_id, cutoff)
        scopes = tuple(
            PeerScope(
                row["scope_id"], row["country"], row["region"], row["audience"],
                row["platform"], row["channel"], row["device"], row["os"],
                row["language"], row["age_band"],
            )
            for row in db.execute(
                "SELECT DISTINCT s.* " + base + condition + " ORDER BY s.scope_id", params
            )
        )
        deliveries = tuple(
            delivery_from_row(row)
            for row in db.execute(
                "SELECT d.* " + base + condition + " ORDER BY d.delivery_id", params
            )
        )
        outcomes = tuple(
            outcome_from_row(row, request.as_of)
            for row in db.execute(
                "SELECT o.* " + base
                + " JOIN outcome_db.outcome_reports AS o ON o.delivery_id = d.delivery_id "
                + condition
                + " AND o.reported_on <= ? ORDER BY o.delivery_id, o.reported_on, o.report_id",
                (*params, cutoff),
            )
        )
        secondary = tuple(
            secondary_from_row(row, request.as_of)
            for row in db.execute(
                "SELECT r.* " + base
                + " JOIN secondary_db.secondary_reports AS r ON r.delivery_id = d.delivery_id "
                + condition
                + " AND r.reported_on <= ? ORDER BY r.delivery_id, r.reported_on, r.report_id",
                (*params, cutoff),
            )
        )
    return PeerEvidence(request, ads, scopes, deliveries, outcomes, secondary)


def _latest(reports: List[Union[OutcomeReport, SecondaryReport]]) -> Optional[Union[OutcomeReport, SecondaryReport]]:
    if not reports:
        return None
    latest = max(report.reported_on for report in reports)
    selected = [report for report in reports if report.reported_on == latest]
    if len(selected) != 1:
        raise ValueError("ambiguous report revisions on {}".format(latest))
    return selected[0]


def assess_peer_secondary_benchmark(
    client: CaseEvidence,
    client_delivery_id: str,
    peer: PeerEvidence,
    peer_delivery_id: str,
) -> SecondaryBenchmarkAssessment:
    """Assess secondary-rate comparability; this does not approve primary benchmarks."""
    if peer.request != client.request:
        raise ValueError("peer evidence must be loaded for the same request and cutoff")
    client_deliveries = {item.delivery_id: item for item in client.deliveries}
    peer_deliveries = {item.delivery_id: item for item in peer.deliveries}
    if client_delivery_id not in client_deliveries or peer_delivery_id not in peer_deliveries:
        raise ValueError("both delivery IDs must be retrieved for this request")
    client_delivery = client_deliveries[client_delivery_id]
    peer_delivery = peer_deliveries[peer_delivery_id]
    client_ad_ids = {ad.ad_id for ad in client.ads if ad.ad_source == "campaign"}
    peer_ad_ids = {ad.ad_id for ad in peer.ads if ad.ad_source == "peer"}
    if client_delivery.ad_id not in client_ad_ids or peer_delivery.ad_id not in peer_ad_ids:
        raise ValueError("deliveries must belong to client and peer ads respectively")
    client_scope = next(
        (scope for scope in client.scopes if scope.scope_id == client_delivery.scope_id), None
    )
    peer_scope = next(
        (scope for scope in peer.scopes if scope.scope_id == peer_delivery.scope_id), None
    )
    if client_scope is None or peer_scope is None:
        raise ValueError("delivery scopes must be retrieved for this request")
    request = client.request

    client_outcome = _latest([
        row for row in client.outcomes if row.delivery_id == client_delivery_id
        and row.stage == "outcome" and row.event == request.success_event
    ])
    peer_outcome = _latest([
        row for row in peer.outcomes if row.delivery_id == peer_delivery_id
        and row.stage == "outcome" and row.event == request.success_event
    ])
    client_secondary = _latest([
        row for row in client.secondary_reports
        if row.delivery_id == client_delivery_id and row.metric == request.secondary_metric
    ])
    peer_secondary = _latest([
        row for row in peer.secondary_reports
        if row.delivery_id == peer_delivery_id and row.metric == request.secondary_metric
    ])

    reasons = []
    sources = [client_delivery_id, peer_delivery_id, client_scope.scope_id, peer_scope.scope_id]
    for report in (client_outcome, peer_outcome, client_secondary, peer_secondary):
        if report is not None:
            sources.append(report.report_id)
    if not isinstance(client_outcome, OutcomeReport) or not isinstance(peer_outcome, OutcomeReport):
        reasons.append("goal_unavailable_or_different")
    elif (
        not client_outcome.measurement_definition
        or not peer_outcome.measurement_definition
        or client_outcome.status != "confirmed"
        or peer_outcome.status != "confirmed"
    ):
        reasons.append("goal_definition_or_outcome_unavailable")
    if not isinstance(client_secondary, SecondaryReport) or not isinstance(peer_secondary, SecondaryReport):
        reasons.append("secondary_metric_unavailable_or_different")
    elif (
        client_secondary.status != "confirmed" or peer_secondary.status != "confirmed"
        or not client_secondary.denominator or not peer_secondary.denominator
        or client_secondary.window_days <= 0 or peer_secondary.window_days <= 0
    ):
        reasons.append("secondary_rate_unavailable")

    if not reasons:
        assert isinstance(client_outcome, OutcomeReport) and isinstance(peer_outcome, OutcomeReport)
        assert isinstance(client_secondary, SecondaryReport) and isinstance(peer_secondary, SecondaryReport)
        assert client_outcome.measurement_definition and peer_outcome.measurement_definition
        result = assess_peer_benchmark(
            BenchmarkContext(client_outcome.measurement_definition, client_scope.audience, client_secondary.window_days),
            BenchmarkContext(peer_outcome.measurement_definition, peer_scope.audience, peer_secondary.window_days),
        )
        reasons.extend(result.mismatches)
    elif " ".join(client_scope.audience.split()).casefold() != " ".join(peer_scope.audience.split()).casefold():
        reasons.append("audience")
    return SecondaryBenchmarkAssessment(not reasons, tuple(reasons), tuple(sources))
