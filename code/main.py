import argparse
from pathlib import Path
import sys

from data_access.request_loader import load_marketing_requests


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Run the HackerRank campaign allocation agent"
    )
    parser.add_argument(
        "--requests",
        type=Path,
        default=REPOSITORY_ROOT / "dataset" / "marketing_requests.csv",
        help="CSV containing scored or sample marketing requests",
    )
    args = parser.parse_args(argv)

    requests = load_marketing_requests(args.requests)
    print("Loaded {} campaign requests".format(len(requests)))
    print(
        "No case processor has been configured; use run_full_requests() "
        "from agent/full_run.py"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
