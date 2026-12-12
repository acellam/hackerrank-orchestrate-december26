import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Optional, Union


DEFAULT_BRIEFS_DIR = Path(__file__).resolve().parents[2] / "dataset" / "campaign_briefs"
_BULLET_PATTERN = re.compile(r"^\s*-\s+\*\*([^*]+)\*\*\s+(.+?)\s*$")
_BUDGET_PATTERN = re.compile(r"USD\s+([0-9]+(?:\.[0-9]+)?)\.?")


@dataclass(frozen=True)
class CampaignBrief:
    campaign_id: str
    title: str
    goal: str
    audience: str  # The complete campaign-description section; briefs have no audience-only field.
    qualifying_outcome: str
    budget_usd: Decimal
    decision_deadline: str


def _bullet_value(markdown: str, label: str, source: Path) -> str:
    matches = []
    for line in markdown.splitlines():
        match = _BULLET_PATTERN.match(line)
        if match and match.group(1).strip() == label:
            matches.append(match.group(2).strip())
    if len(matches) != 1:
        raise ValueError(
            "{}: expected one {!r} field, found {}".format(
                source, label, len(matches)
            )
        )
    return matches[0]


def _section_text(markdown: str, heading: str, source: Path) -> str:
    lines = markdown.splitlines()
    expected_heading = "## " + heading
    try:
        start = lines.index(expected_heading) + 1
    except ValueError as exc:
        raise ValueError(
            "{}: missing section {!r}".format(source, heading)
        ) from exc

    content = []
    for line in lines[start:]:
        stripped = line.strip()
        if stripped.startswith("#"):
            break
        if stripped:
            content.append(stripped)
    if not content:
        raise ValueError("{}: section {!r} is empty".format(source, heading))
    return " ".join(content)


def _parse_budget(value: str, source: Path) -> Decimal:
    match = _BUDGET_PATTERN.fullmatch(value)
    if not match:
        raise ValueError(
            "{}: total budget must be written as 'USD <amount>', got {!r}".format(
                source, value
            )
        )
    try:
        budget = Decimal(match.group(1))
    except InvalidOperation as exc:
        raise ValueError(
            "{}: invalid total budget {!r}".format(source, value)
        ) from exc
    if not budget.is_finite():
        raise ValueError("{}: total budget must be finite".format(source))
    return budget


def _campaign_id(markdown: str, source: Path) -> str:
    value = _bullet_value(markdown, "Campaign ID", source)
    match = re.fullmatch(r"`([^`]+)`", value)
    if not match:
        raise ValueError(
            "{}: Campaign ID must be enclosed in backticks, got {!r}".format(
                source, value
            )
        )
    return match.group(1)


def _find_brief_path(campaign_id: str, briefs_dir: Path) -> Path:
    found: Optional[Path] = None
    for path in sorted(briefs_dir.glob("*.md")):
        markdown = path.read_text(encoding="utf-8")
        if _campaign_id(markdown, path) != campaign_id:
            continue
        if found is not None:
            raise ValueError(
                "duplicate campaign_id {!r} in {} and {}".format(
                    campaign_id, found, path
                )
            )
        found = path
    if found is None:
        raise ValueError(
            "no campaign brief found for campaign_id {!r} in {}".format(
                campaign_id, briefs_dir
            )
        )
    return found


def load_campaign_brief(
    campaign_id: str, briefs_dir: Union[str, Path] = DEFAULT_BRIEFS_DIR
) -> CampaignBrief:
    if not campaign_id.strip():
        raise ValueError("campaign_id must not be empty")

    directory = Path(briefs_dir)
    source = _find_brief_path(campaign_id, directory)
    markdown = source.read_text(encoding="utf-8")
    title = next(
        (line[2:].strip() for line in markdown.splitlines() if line.startswith("# ")),
        "",
    )
    if not title:
        raise ValueError("{}: missing level-one title".format(source))

    return CampaignBrief(
        campaign_id=campaign_id,
        title=title,
        goal=_bullet_value(markdown, "Primary metric", source),
        audience=_section_text(markdown, "What the campaign is about", source),
        qualifying_outcome=_bullet_value(markdown, "Qualifying outcome", source),
        budget_usd=_parse_budget(
            _bullet_value(markdown, "Total budget", source), source
        ),
        decision_deadline=_bullet_value(markdown, "Decision deadline", source),
    )
