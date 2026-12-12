import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import List, Optional, Union

from evidence.cutoff import is_on_or_before_cutoff, validate_as_of


DEFAULT_VIDEO_SEGMENTS_DB = (
    Path(__file__).resolve().parents[2]
    / "dataset"
    / "video_segment_metrics.sqlite"
)


@dataclass(frozen=True)
class VideoSegmentRecord:
    segment_report_id: str
    delivery_id: str
    segment_start_ms: int
    segment_end_ms: int
    playbacks_at_start: int
    playbacks_at_end: int
    retention_rate: Optional[Decimal]
    cta_clicks: Optional[int]
    reported_on: date


def video_segment_from_row(row: sqlite3.Row) -> VideoSegmentRecord:
    start = row["playbacks_at_start"]
    end = row["playbacks_at_end"]
    return VideoSegmentRecord(
        segment_report_id=row["segment_report_id"],
        delivery_id=row["delivery_id"],
        segment_start_ms=row["segment_start_ms"],
        segment_end_ms=row["segment_end_ms"],
        playbacks_at_start=start,
        playbacks_at_end=end,
        retention_rate=Decimal(end) / Decimal(start) if start else None,
        cta_clicks=row["cta_clicks"],
        reported_on=date.fromisoformat(row["reported_on"]),
    )


def load_video_segments(
    delivery_id: str,
    as_of: date,
    database_path: Union[str, Path] = DEFAULT_VIDEO_SEGMENTS_DB,
) -> List[VideoSegmentRecord]:
    if not delivery_id.strip():
        raise ValueError("delivery_id must not be empty")
    validate_as_of(as_of)

    with closing(sqlite3.connect(str(database_path))) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """
            SELECT segment_report_id, delivery_id, segment_start_ms,
                   segment_end_ms, playbacks_at_start, playbacks_at_end,
                   cta_clicks, reported_on
            FROM video_segment_metrics
            WHERE delivery_id = ?
            ORDER BY segment_start_ms, segment_end_ms, segment_report_id
            """,
            (delivery_id,),
        ).fetchall()

    segments = [video_segment_from_row(row) for row in rows]
    return [
        segment
        for segment in segments
        if is_on_or_before_cutoff(segment.reported_on, as_of)
    ]
