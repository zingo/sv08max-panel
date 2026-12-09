#!/usr/bin/env python3
"""Render one page of a TFT as HTML using an external nxwright install.

The TFT and generated assets are user-supplied/local only. Do not commit them.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import tomllib

ROOT = Path(__file__).resolve().parents[1]


def _find_nxwright(explicit: str | None) -> str:
    command = explicit or shutil.which("nxwright")
    if not command:
        raise SystemExit(
            "nxwright not found. Install it locally (Python 3.11+):\n"
            '  pip install "nxwright @ git+https://github.com/nixiewright/nxwright.git"'
        )
    return command


def _page_name(source: Path, page_id: int) -> str:
    app = tomllib.loads((source / "app.toml").read_text(encoding="utf-8"))
    pages = app.get("pages", [])
    if not 0 <= page_id < len(pages):
        raise SystemExit(f"page {page_id} not in app.toml (0..{len(pages) - 1})")
    return str(pages[page_id])


def _page_data(page_file: Path) -> dict:
    page = tomllib.loads(page_file.read_text(encoding="utf-8"))
    result: dict[str, object] = {}
    for component in page.get("component", []):
        if not all(key in component for key in ("x", "y", "w", "h")):
            continue
        attrs: dict[str, object] = {
            "type": component.get("type"),
            "x": component["x"],
            "y": component["y"],
            "w": component["w"],
            "h": component["h"],
        }
        if "txt" in component:
            attrs["txt"] = component["txt"]
        result[str(component["name"])] = attrs
    return {"page": 0, "width": 480, "height": 272, "objects": result}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("tft", type=Path)
    parser.add_argument("page", type=int)
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--nxwright", help="path to nxwright")
    parser.add_argument("--source-dir", type=Path, help="reuse/keep decompiled source")
    args = parser.parse_args()

    nxwright = _find_nxwright(args.nxwright)
    if args.source_dir:
        source = args.source_dir
        source.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [nxwright, "decompile", str(args.tft), str(source)],
            check=True,
        )
        temporary = None
    else:
        temporary = tempfile.TemporaryDirectory(prefix="tft-page-")
        source = Path(temporary.name)
        subprocess.run(
            [nxwright, "decompile", str(args.tft), str(source)],
            check=True,
        )

    page_name = _page_name(source, args.page)
    page_file = source / "pages" / f"{page_name}.page.toml"
    data = _page_data(page_file)
    data["page"] = args.page

    page_meta = tomllib.loads(page_file.read_text(encoding="utf-8")).get("page", {})
    picture = page_meta.get("pic")
    background = source / "pictures" / f"{picture}.png" if picture else None
    if background is not None and not background.exists():
        background = None

    json_file = source / f"page{args.page}.json"
    json_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
    command = [
        sys.executable,
        str(ROOT / "tools" / "render-page.py"),
        str(json_file),
        "-o",
        str(args.output),
    ]
    if background is not None:
        command.extend(["--background", str(background)])
    subprocess.run(command, check=True)
    if temporary is not None:
        temporary.cleanup()
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
