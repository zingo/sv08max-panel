#!/usr/bin/env python3
"""Render TFT pages as HTML using an external nxwright install.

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


def _load_app(source: Path) -> list[str]:
    app = tomllib.loads((source / "app.toml").read_text(encoding="utf-8"))
    return [str(page) for page in app.get("pages", [])]


def _page_name(source: Path, page_id: int) -> str:
    pages = _load_app(source)
    if not 0 <= page_id < len(pages):
        raise SystemExit(f"page {page_id} not in app.toml (0..{len(pages) - 1})")
    return pages[page_id]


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


def _render_page(
    source: Path, page_id: int, page_name: str, html_dir: Path
) -> Path:
    page_file = source / "pages" / f"{page_name}.page.toml"
    data = _page_data(page_file)
    data["page"] = page_id
    page_meta = tomllib.loads(page_file.read_text(encoding="utf-8")).get("page", {})
    picture = page_meta.get("pic")
    background = source / "pictures" / f"{picture}.png" if picture else None
    if background is not None and not background.exists():
        background = None
    json_file = html_dir / f"{page_id:02d}-{page_name}.json"
    html_file = html_dir / f"{page_id:02d}-{page_name}.html"
    json_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
    command = [
        sys.executable,
        str(ROOT / "tools" / "render-page.py"),
        str(json_file),
        "-o",
        str(html_file),
    ]
    if background is not None:
        command.extend(["--background", str(background)])
    subprocess.run(command, check=True)
    return html_file


def _add_navigation(rendered: list[tuple[Path, int, str]]) -> None:
    for index, (html_file, page_id, page_name) in enumerate(rendered):
        prev_file = rendered[index - 1][0].name if index > 0 else "index.html"
        next_file = (
            rendered[index + 1][0].name
            if index + 1 < len(rendered)
            else "index.html"
        )
        nav = (
            '<div style="position:sticky;top:0;z-index:10;background:#0b1120;'
            'padding:8px 12px;border-bottom:1px solid #374151;'
            'font-family:sans-serif">'
            f'<a style="color:#93c5fd;margin-right:16px" href="{prev_file}">← Prev</a>'
            '<a style="color:#93c5fd;margin-right:16px" href="index.html">Index</a>'
            f'<a style="color:#93c5fd;margin-right:16px" href="{next_file}">Next →</a>'
            f'<span style="color:#9ca3af">Page {page_id}: {page_name}</span></div>'
        )
        text = html_file.read_text(encoding="utf-8")
        if "<body>" in text:
            text = text.replace("<body>", "<body>" + nav, 1)
        html_file.write_text(text, encoding="utf-8")


def _render_all(
    nxwright: str,
    tft: Path,
    out: Path,
    source_dir: Path | None,
) -> int:
    source = source_dir or out / "source"
    if source_dir is None:
        shutil.rmtree(source, ignore_errors=True)
    source.mkdir(parents=True, exist_ok=True)
    subprocess.run([nxwright, "decompile", str(tft), str(source)], check=True)

    html_dir = out / "html"
    shutil.rmtree(html_dir, ignore_errors=True)
    html_dir.mkdir(parents=True, exist_ok=True)
    listings = out / "listings"
    listings.mkdir(parents=True, exist_ok=True)
    listing = subprocess.run(
        [nxwright, "tft-listing", str(tft)],
        check=True,
        capture_output=True,
        text=True,
    )
    (listings / "tft-listing.txt").write_text(listing.stdout, encoding="utf-8")

    pages = _load_app(source)
    rendered: list[tuple[Path, int, str]] = []
    links: list[str] = []
    for page_id, page_name in enumerate(pages):
        page_file = source / "pages" / f"{page_name}.page.toml"
        if not page_file.exists():
            continue
        html_file = _render_page(source, page_id, page_name, html_dir)
        rendered.append((html_file, page_id, page_name))
        links.append(
            f'<li><a href="{html_file.name}">{page_id}: {page_name}</a></li>'
        )

    _add_navigation(rendered)
    index = html_dir / "index.html"
    index.write_text(
        '<!doctype html><meta charset="utf-8"><title>TFT pages</title>'
        '<body style="background:#111;color:#eee;font-family:sans-serif">'
        "<h1>TFT pages</h1><ul>" + "\n".join(links) + "</ul></body>",
        encoding="utf-8",
    )
    print(index)
    print(f"{len(links)} pages")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("tft", type=Path)
    parser.add_argument("page", nargs="?", type=int)
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--all", action="store_true", dest="all_pages")
    parser.add_argument("--nxwright", help="path to nxwright")
    parser.add_argument("--source-dir", type=Path, help="reuse/keep decompiled source")
    args = parser.parse_args()

    nxwright = _find_nxwright(args.nxwright)
    if args.all_pages:
        if args.page is not None:
            parser.error("do not pass a page with --all")
        return _render_all(nxwright, args.tft, args.output, args.source_dir)

    if args.page is None:
        parser.error("pass a page, or use --all")
    if args.source_dir:
        source = args.source_dir
        source.mkdir(parents=True, exist_ok=True)
        subprocess.run([nxwright, "decompile", str(args.tft), str(source)], check=True)
        temporary = None
    else:
        temporary = tempfile.TemporaryDirectory(prefix="tft-page-")
        source = Path(temporary.name)
        subprocess.run([nxwright, "decompile", str(args.tft), str(source)], check=True)

    page_name = _page_name(source, args.page)
    _render_page(source, args.page, page_name, args.output.parent)
    if temporary is not None:
        temporary.cleanup()
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
