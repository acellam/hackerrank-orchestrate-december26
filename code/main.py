import argparse
from pathlib import Path
import sys

from agent.full_run import run_full_requests
from agent.processor import process_request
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
    output_path = REPOSITORY_ROOT / "output.csv"
    cache_path = REPOSITORY_ROOT / ".full_run_cache.jsonl"
    records = run_full_requests(
        requests, process_request, output_path, cache_path, batch_size=25
    )
    print("Wrote {} campaign allocations to {}".format(len(records), output_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
