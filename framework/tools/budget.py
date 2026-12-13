"""Offline advisory only. Accepts current input counts, not cumulative usage."""

import argparse


def advise(limit, used, growth, checkpoint=70, hold=85):
    if limit is None or used is None:
        return "checkpoint-per-phase"
    if used * 100 >= hold * limit:
        return "hold-large-reads"
    if used * 100 >= checkpoint * limit:
        return "checkpoint-before-next-stage"
    if growth is None:
        return "bound-next-stage"
    if (used + growth) * 100 >= checkpoint * limit:
        return "checkpoint-before-next-stage"
    return "continue"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("limit", "used", "growth"):
        parser.add_argument("--" + field, type=int)
    parser.add_argument(
        "--checkpoint",
        type=int,
        default=70,
        help="checkpoint threshold percentage (default: 70)",
    )
    parser.add_argument(
        "--hold", type=int, default=85, help="hold threshold percentage (default: 85)"
    )
    args = parser.parse_args()
    if args.limit == 0 or any(
        v is not None and v < 0 for v in (args.limit, args.used, args.growth)
    ):
        parser.error("limit must be positive and token counts nonnegative")
    if not 0 < args.checkpoint < args.hold <= 100:
        parser.error("thresholds must satisfy 0 < checkpoint < hold <= 100")
    print(advise(**vars(args)))
