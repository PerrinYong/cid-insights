"""Standalone build-web step for local and CI execution."""

from run import main

if __name__ == "__main__":
    raise SystemExit(main("build-web"))
