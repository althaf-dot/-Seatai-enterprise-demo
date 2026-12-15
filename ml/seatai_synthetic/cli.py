from __future__ import annotations

import argparse
import json
from pathlib import Path

from .generator import LAYOUTS, generate_dataset


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="seatai-synthetic", description="Generate synthetic seating plans for training only")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--count", type=int, default=70)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--layouts", default=",".join(LAYOUTS), help="Comma-separated layout families")
    parser.add_argument("--width", type=int, default=1600)
    parser.add_argument("--height", type=int, default=1100)
    args = parser.parse_args(argv)
    summary = generate_dataset(
        args.output,
        count=args.count,
        seed=args.seed,
        layouts=[item.strip() for item in args.layouts.split(",") if item.strip()],
        width=args.width,
        height=args.height,
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
