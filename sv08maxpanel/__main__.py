"""Entry point."""

from __future__ import annotations

import argparse
import asyncio
from typing import List, Optional

from .config import load_config
from .logging import setup_logging
from .moonraker.state import PrinterState
from .ui.app import App


async def _run(config) -> None:
    # Build the app inside the running loop: Python 3.9 binds asyncio
    # primitives (Queue/Lock) to the loop that exists at creation time.
    app = App(config, PrinterState())
    await app.run()


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="sv08maxpanel")
    parser.add_argument("--config", default=None, help="TOML config path")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args(argv)

    setup_logging(args.log_level)
    config = load_config(args.config)
    try:
        asyncio.run(_run(config))
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
