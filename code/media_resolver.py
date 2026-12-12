from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Union


DEFAULT_DATASET_DIR = Path(__file__).resolve().parents[1] / "dataset"
_IMAGE_EXTENSIONS = {".jpg"}
_VIDEO_EXTENSIONS = {".mp4"}


@dataclass(frozen=True)
class MediaAsset:
    path: Path
    media_type: str


def _classify_media(path: Path) -> str:
    extension = path.suffix.lower()
    if extension in _IMAGE_EXTENSIONS:
        return "image"
    if extension in _VIDEO_EXTENSIONS:
        return "video"
    raise ValueError(
        "unsupported media extension {!r} for {}".format(extension, path)
    )


def resolve_media_paths(
    media_path: Optional[str], dataset_dir: Union[str, Path] = DEFAULT_DATASET_DIR
) -> List[MediaAsset]:
    if media_path is None or not media_path.strip():
        return []

    root = Path(dataset_dir).resolve()
    assets = []
    for relative_path in media_path.splitlines():
        relative_path = relative_path.strip()
        if not relative_path:
            continue

        resolved_path = (root / relative_path).resolve()
        try:
            resolved_path.relative_to(root / "media")
        except ValueError as exc:
            raise ValueError(
                "media path must resolve under dataset/media: {!r}".format(
                    relative_path
                )
            ) from exc
        if not resolved_path.is_file():
            raise FileNotFoundError(
                "media asset does not exist: {}".format(resolved_path)
            )
        assets.append(
            MediaAsset(
                path=resolved_path,
                media_type=_classify_media(resolved_path),
            )
        )
    return assets
