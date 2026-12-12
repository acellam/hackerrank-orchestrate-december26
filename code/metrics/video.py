from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Iterable, List, Optional, Union

from data_access.ad_catalog_accessor import AdRecord
from data_access.delivery_accessor import DeliveryRecord
from data_access.media_resolver import DEFAULT_DATASET_DIR, resolve_media_paths
from data_access.video_segment_accessor import VideoSegmentRecord
from evidence.cutoff import is_on_or_before_cutoff, validate_as_of


@dataclass(frozen=True)
class VideoSegmentAnalysis:
    segment_report_id: str
    delivery_id: str
    ad_id: str
    original_video: Path
    start_ms: int
    end_ms: int
    playbacks_at_start: int
    playbacks_at_end: int
    drop_off_count: int
    retention_rate: Optional[Decimal]
    cta_clicks: Optional[int]


def analyze_video_segments(
    delivery: DeliveryRecord,
    ad: AdRecord,
    segments: Iterable[VideoSegmentRecord],
    as_of: date,
    dataset_dir: Union[str, Path] = DEFAULT_DATASET_DIR,
) -> List[VideoSegmentAnalysis]:
    validate_as_of(as_of)
    if delivery.ad_id != ad.ad_id:
        raise ValueError("delivery and ad IDs do not match")
    if not is_on_or_before_cutoff(delivery.delivery_date, as_of):
        raise ValueError("delivery is after the cutoff")

    videos = [
        asset.path
        for asset in resolve_media_paths(ad.media_path, dataset_dir)
        if asset.media_type == "video"
    ]
    if len(videos) != 1:
        raise ValueError("ad must identify exactly one original video")

    analyses = []
    for segment in segments:
        if segment.delivery_id != delivery.delivery_id:
            raise ValueError("segment and delivery IDs do not match")
        if not is_on_or_before_cutoff(segment.reported_on, as_of):
            continue
        if (
            segment.segment_start_ms < 0
            or segment.segment_end_ms <= segment.segment_start_ms
            or segment.playbacks_at_start < 0
            or not 0 <= segment.playbacks_at_end <= segment.playbacks_at_start
            or (segment.cta_clicks is not None and segment.cta_clicks < 0)
        ):
            raise ValueError(
                "invalid video segment {!r}".format(segment.segment_report_id)
            )
        starts = segment.playbacks_at_start
        ends = segment.playbacks_at_end
        analyses.append(
            VideoSegmentAnalysis(
                segment_report_id=segment.segment_report_id,
                delivery_id=delivery.delivery_id,
                ad_id=ad.ad_id,
                original_video=videos[0],
                start_ms=segment.segment_start_ms,
                end_ms=segment.segment_end_ms,
                playbacks_at_start=starts,
                playbacks_at_end=ends,
                drop_off_count=starts - ends,
                retention_rate=Decimal(ends) / Decimal(starts) if starts else None,
                cta_clicks=segment.cta_clicks,
            )
        )
    return sorted(
        analyses, key=lambda item: (item.start_ms, item.end_ms, item.segment_report_id)
    )
