import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Union


DEFAULT_ADS_DB = Path(__file__).resolve().parents[1] / "dataset" / "ads.sqlite"


@dataclass(frozen=True)
class AdRecord:
    ad_id: str
    campaign_id: str
    ad_copy: Optional[str]
    cta: Optional[str]
    media_path: str
    ad_source: str
    brand: str


def load_ads_for_campaign(
    campaign_id: str, database_path: Union[str, Path] = DEFAULT_ADS_DB
) -> List[AdRecord]:
    if not campaign_id.strip():
        raise ValueError("campaign_id must not be empty")

    with closing(sqlite3.connect(str(database_path))) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            """
            SELECT ad_id, campaign_id, ad_copy, cta, media_path, ad_source, brand
            FROM ads
            WHERE campaign_id = ?
            ORDER BY ad_source, ad_id
            """,
            (campaign_id,),
        ).fetchall()

    if not rows:
        raise LookupError("no ads found for campaign_id {!r}".format(campaign_id))
    return [
        AdRecord(
            ad_id=row["ad_id"],
            campaign_id=row["campaign_id"],
            ad_copy=row["ad_copy"],
            cta=row["cta"],
            media_path=row["media_path"],
            ad_source=row["ad_source"],
            brand=row["brand"],
        )
        for row in rows
    ]
