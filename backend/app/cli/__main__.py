"""Dispatcher CLI utama: python -m app.cli <subcommand>."""

from __future__ import annotations

import sys


def main() -> None:
    if len(sys.argv) < 2:
        print(
            "Penggunaan: python -m app.cli <subcommand>\n"
            "Subcommand: backfill, create_admin, seed, simulate, purge, import_csv"
        )
        return
    cmd = sys.argv[1]
    sys.argv = [f"app.cli.{cmd}"] + sys.argv[2:]
    match cmd:
        case "backfill":
            from app.cli.backfill import main as m

            m()
        case "create_admin":
            from app.cli.create_admin import main as m

            m()
        case "seed":
            from app.cli.seed import main as m

            m()
        case "simulate":
            from app.cli.simulate import main as m

            m()
        case "purge":
            from app.cli.purge import main as m

            m()
        case "import_csv":
            from app.cli.import_csv import main as m

            m()
        case _:
            print(f"Subcommand tidak dikenal: {cmd}")
            sys.exit(1)


if __name__ == "__main__":
    main()
