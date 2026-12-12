import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import List, Optional, Union


DEFAULT_VIDEO_SEGMENTS_DB = (
    Path(__file__).resolve().parents[1]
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


def load_video_segments(
    delivery_id: str,
    as_of: date,
    database_path: Union[str, Path] = DEFAULT_VIDEO_SEGMENTS_DB,
) -> List[VideoSegmentRecord]:
    if not delivery_id.strip():
        raise ValueError("delivery_id must not be empty")
    if not isinstance(as_of, date) or isinstance(as_of, datetime):
        raise TypeError("as_of must be a date")

    with closing(sqlite3.connect(str(database_path))) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """
            SELECT segment_report_id, delivery_id, segment_start_ms,
                   segment_end_ms, playbacks_at_start, playbacks_at_end,
                   cta_clicks, reported_on
            FROM video_segment_metrics
            WHERE delivery_id = ?
              AND reported_on <= ?
            ORDER BY segment_start_ms, segment_end_ms, segment_report_id
            """,
            (delivery_id, as_of.isoformat()),
        ).fetchall()

    segments = []
    for row in rows:
        playbacks_at_start = row["playbacks_at_start"]
        playbacks_at_end = row["playbacks_at_end"]
        retention_rate = (
            Decimal(playbacks_at_end) / Decimal(playbacks_at_start)
            if playbacks_at_start
            else None
        )
        segments.append(
            VideoSegmentRecord(
                segment_report_id=row["segment_report_id"],
                delivery_id=row["delivery_id"],
                segment_start_ms=row["segment_start_ms"],
                segment_end_ms=row["segment_end_ms"],
                playbacks_at_start=playbacks_at_start,
                playbacks_at_end=playbacks_at_end,
                retention_rate=retention_rate,
                cta_clicks=row["cta_clicks"],
                reported_on=date.fromisoformat(row["reported_on"]),
            )
        )
    return segments
