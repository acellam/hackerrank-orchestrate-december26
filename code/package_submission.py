import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Union


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


def package_submission(
    destination: Union[str, Path] = REPOSITORY_ROOT / "code.zip",
) -> Path:
    destination = Path(destination)
    destination.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as directory:
        stage = Path(directory)
        for filename in (
            "AGENTS.md",
            "README.md",
            "SUBMISSION.md",
            "problem_statement.md",
        ):
            source = REPOSITORY_ROOT / filename
            if source.exists():
                shutil.copy2(source, stage / filename)

        shutil.copytree(REPOSITORY_ROOT / "code", stage / "code", ignore=shutil.ignore_patterns(
            "__pycache__", "*.pyc", ".pytest_cache", "submission-stage"
        ))

        cache = REPOSITORY_ROOT / ".full_run_cache.jsonl"
        if cache.exists():
            shutil.copy2(
                cache,
                stage / "code" / "evaluation" / "scored_agent_traces.jsonl",
            )

        with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(stage.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(stage).as_posix())
    return destination
