"""Doctor-only client fixtures. Never use this entry point to select a main model."""

from pick import main

if __name__ == "__main__":
    raise SystemExit(main(diagnostic=True))
