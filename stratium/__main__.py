"""Allow `python -m stratium` execution."""

from stratium.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
