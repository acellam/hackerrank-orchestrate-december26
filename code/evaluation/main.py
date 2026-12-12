import csv
import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Iterable, List, Union

from agent.tools import load_case_evidence
from data_access.request_loader import RequestRecord
from output.validation import validate_output_csv


@dataclass(frozen=True)
class EvaluationVerdict:
    case_id: str
    verdict: str
    reason: str


def check_evidence_references(request: RequestRecord, references: List[dict]) -> List[str]:
    """Reject evidence IDs that were not retrieved for this case at its cutoff."""
    evidence = load_case_evidence(request)
    allowed = (
        {request.case_id, evidence.brief.campaign_id}
        | {item.scope_id for item in evidence.scopes}
        | {item.ad_id for item in evidence.ads}
        | {item.delivery_id for item in evidence.deliveries}
        | {item.report_id for item in evidence.outcomes}
        | {item.report_id for item in evidence.secondary_reports}
        | {item.limit_id for item in evidence.limits}
        | {item.comparison_id for item in evidence.comparisons}
        | {item.segment_report_id for item in evidence.video_segments}
    )
    unknown = sorted({
        reference.get("source_id")
        for reference in references
        if not isinstance(reference.get("source_id"), str)
        or reference["source_id"] not in allowed
    })
    return unknown


def evaluate_output(
    requests: Iterable[RequestRecord],
    output_path: Union[str, Path],
) -> List[EvaluationVerdict]:
    requests = list(requests)
    output_path = Path(output_path)
    validate_output_csv(output_path, requests)

    request_by_id = {request.case_id: request for request in requests}
    verdicts = []
    with output_path.open("r", encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            request = request_by_id[row["case_id"]]
            allocations = json.loads(row["allocations_json"], parse_float=Decimal)
            decision_metrics = json.loads(
                row["decision_metrics_json"], parse_float=Decimal
            )
            comparisons = json.loads(row["comparisons_json"], parse_float=Decimal)
            evidence_refs = json.loads(row["evidence_refs_json"], parse_float=Decimal)

            allocation_total = sum(
                (item["allocation_usd"] for item in allocations),
                Decimal("0"),
            )
            unallocated = Decimal(row["unallocated_budget_usd"])
            if allocation_total + unallocated != request.budget_usd:
                verdict = "fail"
                reason = "Evidence: rollout and unallocated budget do not reconcile."
            elif not row["rationale"].strip():
                verdict = "fail"
                reason = "Reasoning: rationale is missing."
            elif not evidence_refs:
                verdict = "fail"
                reason = "Evidence: no evidence references support the recommendation."
            else:
                unknown_refs = check_evidence_references(request, evidence_refs)
                if unknown_refs:
                    verdict = "fail"
                    reason = (
                        "Evidence: references were not retrieved for this case "
                        "and cutoff: {}"
                    ).format(", ".join(str(item) for item in unknown_refs))
                    verdicts.append(EvaluationVerdict(row["case_id"], verdict, reason))
                    continue
                allocation_keys = {
                    (item["ad_variant_id"], item["scope"]["scope_id"])
                    for item in allocations
                }
                failed_allocation = any(
                    (
                        metric["ad_variant_id"],
                        metric["scope"]["scope_id"],
                    ) in allocation_keys
                    and metric["secondary"]["meets_limit"] is not True
                    for metric in decision_metrics
                )
                if failed_allocation:
                    verdict = "fail"
                    reason = "Decision: an allocated placement has a failed secondary limit."
                else:
                    verdict = "pass"
                    reason = (
                        "Evidence, reasoning, and decision checks passed; "
                        "{} placement(s), {} comparison(s), and "
                        "{} evidence reference(s) reviewed."
                    ).format(
                        len(allocations),
                        len(comparisons),
                        len(evidence_refs),
                    )
            verdicts.append(EvaluationVerdict(row["case_id"], verdict, reason))
    return verdicts


def write_evaluation_report(
    verdicts: Iterable[EvaluationVerdict],
    path: Union[str, Path],
) -> None:
    verdicts = list(verdicts)
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    passed = sum(verdict.verdict == "pass" for verdict in verdicts)
    lines = [
        "# Evaluator Report",
        "",
        "Overall: {}/{} cases passed".format(passed, len(verdicts)),
        "",
    ]
    for verdict in verdicts:
        lines.extend([
            "## {}".format(verdict.case_id),
            "",
            "- Verdict: {}".format(verdict.verdict),
            "- Reason: {}".format(verdict.reason),
            "",
        ])
    destination.write_text("\n".join(lines), encoding="utf-8")