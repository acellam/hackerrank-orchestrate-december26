import csv
import os
import tempfile
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Union

from data_access.request_loader import RequestRecord
from output.serialization import serialize_json_array
from output.validation import OUTPUT_FIELDS, validate_output_csv


DEFAULT_OUTPUT_PATH = Path(__file__).resolve().parents[2] / "output.csv"


@dataclass(frozen=True)
class OutputRecord:
    case_id: str
    allocations: List[Dict[str, object]]
    unallocated_budget_usd: Decimal
    decision_metrics: List[Dict[str, object]]
    creative_recommendations: List[Dict[str, object]]
    comparisons: List[Dict[str, object]]
    evidence_refs: List[Dict[str, object]]
    rationale: str


def write_output_csv(
    records: Iterable[OutputRecord],
    requests: Iterable[RequestRecord],
    path: Union[str, Path] = DEFAULT_OUTPUT_PATH,
) -> None:
    destination = Path(path)
    temporary_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=destination.parent,
            prefix=".output-",
            suffix=".csv",
            delete=False,
        ) as stream:
            temporary_path = Path(stream.name)
            writer = csv.DictWriter(stream, fieldnames=OUTPUT_FIELDS, lineterminator="\n")
            writer.writeheader()
            for record in records:
                writer.writerow({
                    "case_id": record.case_id,
                    "allocations_json": serialize_json_array(record.allocations),
                    "unallocated_budget_usd": str(record.unallocated_budget_usd),
                    "decision_metrics_json": serialize_json_array(record.decision_metrics),
                    "creative_recommendations_json": serialize_json_array(
                        record.creative_recommendations
                    ),
                    "comparisons_json": serialize_json_array(record.comparisons),
                    "evidence_refs_json": serialize_json_array(record.evidence_refs),
                    "rationale": record.rationale,
                })
        validate_output_csv(temporary_path, requests)
        os.replace(temporary_path, destination)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()
