import json
from decimal import Decimal
from pathlib import Path
from typing import Callable, Iterable, Iterator, List, Optional, Union

from data_access.request_loader import RequestRecord
from output.serialization import serialize_json_array
from output.writer import OutputRecord, write_output_csv


CaseProcessor = Callable[[RequestRecord], OutputRecord]


def _batches(items: List[RequestRecord], batch_size: int) -> Iterator[List[RequestRecord]]:
    if not isinstance(batch_size, int) or isinstance(batch_size, bool) or batch_size < 1:
        raise ValueError("batch_size must be a positive integer")
    for start in range(0, len(items), batch_size):
        yield items[start:start + batch_size]


def _parse_json_array(value: str) -> List[dict]:
    parsed = json.loads(value, parse_float=Decimal, parse_int=Decimal)
    if not isinstance(parsed, list) or not all(isinstance(item, dict) for item in parsed):
        raise ValueError("cached record field must be a JSON array")
    return parsed


def load_output_cache(
    cache_path: Union[str, Path],
    requests: Iterable[RequestRecord],
) -> dict:
    path = Path(cache_path)
    if not path.exists():
        return {}
    request_ids = {request.case_id for request in requests}
    cached = {}
    with path.open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                case_id = row["case_id"]
                if case_id not in request_ids:
                    continue
                cached[case_id] = OutputRecord(
                    case_id=case_id,
                    allocations=_parse_json_array(row["allocations_json"]),
                    unallocated_budget_usd=Decimal(row["unallocated_budget_usd"]),
                    decision_metrics=_parse_json_array(row["decision_metrics_json"]),
                    creative_recommendations=_parse_json_array(
                        row["creative_recommendations_json"]
                    ),
                    comparisons=_parse_json_array(row["comparisons_json"]),
                    evidence_refs=_parse_json_array(row["evidence_refs_json"]),
                    rationale=row["rationale"],
                )
            except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
                raise ValueError(
                    "invalid output cache {!s} at line {}".format(path, line_number)
                ) from exc
    return cached


def append_output_cache(cache_path: Union[str, Path], record: OutputRecord) -> None:
    path = Path(cache_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {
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
    }
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def run_full_requests(
    requests: Iterable[RequestRecord],
    processor: CaseProcessor,
    output_path: Union[str, Path],
    cache_path: Union[str, Path],
    batch_size: int = 25,
) -> List[OutputRecord]:
    request_list = list(requests)
    if not request_list:
        raise ValueError("no requests to process")
    if not callable(processor):
        raise TypeError("processor must be callable")

    cached = load_output_cache(cache_path, request_list)
    completed = []
    request_by_id = {request.case_id: request for request in request_list}
    pending = [
        request for request in request_list
        if request.case_id not in cached
    ]

    for batch in _batches(pending, batch_size):
        for request in batch:
            record = processor(request)
            if not isinstance(record, OutputRecord):
                raise TypeError("processor must return an OutputRecord")
            if record.case_id != request.case_id:
                raise ValueError(
                    "processor returned case_id {!r} for {!r}".format(
                        record.case_id, request.case_id
                    )
                )
            append_output_cache(cache_path, record)
            cached[record.case_id] = record

    completed = [cached[request.case_id] for request in request_list]
    write_output_csv(iter(completed), request_list, output_path)
    return completed
