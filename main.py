"""Run the airport explorer from this directory: python main.py."""

from pathlib import Path

from airport_explorer.cli import main


if __name__ == "__main__":
    raise SystemExit(main(default_data_dir=Path(__file__).resolve().parent / "data"))
