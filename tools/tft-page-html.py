#!/usr/bin/env python3
"""Render TFT pages as HTML using an external nxwright install.

The TFT and generated assets are user-supplied/local only. Do not commit them.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import tomllib

try:
    from PIL import Image
except ImportError:  # pragma: no cover - optional thumbnails/metadata
    Image = None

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


PICTURE_KEYS = ("pic", "picc", "picc2")
NAV = (
    '<div style="position:sticky;top:0;z-index:10;background:#0b1120;'
    'padding:8px 12px;border-bottom:1px solid #374151;font-family:sans-serif">'
    '<a style="color:#93c5fd;margin-right:16px" href="index.html">Index</a>'
    '<a style="color:#93c5fd;margin-right:16px" href="pages.html">Pages</a>'
    '<a style="color:#93c5fd;margin-right:16px" href="pictures.html">Pictures</a>'
    '<a style="color:#93c5fd;margin-right:16px" href="animations.html">Animations</a>'
    '<a style="color:#93c5fd;margin-right:16px" href="fonts.html">Fonts</a>'
    '<a style="color:#93c5fd;margin-right:16px" href="app.html">App</a>'
    '<a style="color:#93c5fd;margin-right:16px" href="tft-listing.html">TFT listing</a>'
    '</div>'
)


def picture_usage(
    source: Path, page_ids: dict[str, int]
) -> dict[str, list[tuple[int, str, str]]]:
    usage: dict[str, set[tuple[int, str, str]]] = {}
    for page_file in sorted((source / "pages").glob("*.page.toml")):
        page = tomllib.loads(page_file.read_text(encoding="utf-8"))
        page_name = page.get("page", {}).get("name", page_file.stem)
        page_id = page_ids.get(page_name, 0)
        for key in PICTURE_KEYS:
            value = page.get("page", {}).get(key)
            if value:
                usage.setdefault(str(value), set()).add(
                    (page_id, page_name, "page")
                )
        for component in page.get("component", []):
            name = component.get("name", "?")
            for key in PICTURE_KEYS:
                value = component.get(key)
                if value:
                    usage.setdefault(str(value), set()).add(
                        (page_id, page_name, name)
                    )
    return {key: sorted(value) for key, value in usage.items()}


def page_shell(title: str, body: str) -> str:
    return (
        "<!doctype html><meta charset=\"utf-8\">"
        f"<title>{html.escape(title)}</title>"
        "<body style=\"background:#0b1120;color:#e5e7eb;"
        "font-family:sans-serif;margin:0\">"
        + NAV
        + "<main style=\"padding:16px\">"
        + body
        + "</main></body>"
    )


def generate_pictures(source: Path, html_dir: Path, app: dict) -> Path:
    pictures_dir = html_dir / "pictures"
    pictures_dir.mkdir(exist_ok=True)
    page_ids = {
        str(name): page_id for page_id, name in enumerate(app.get("pages", []))
    }
    usage = picture_usage(source, page_ids)
    names = list(app.get("pictures", []))
    if not names:
        names = [path.stem for path in sorted((source / "pictures").glob("*.png"))]
    cards: list[str] = []
    for name in names:
        original = source / "pictures" / f"{name}.png"
        if not original.exists():
            continue
        dims = "?"
        mode = "?"
        alpha = "?"
        if Image is not None:
            with Image.open(original) as image:
                dims = f"{image.width}×{image.height}"
                mode = image.mode
                if "A" in image.getbands():
                    alpha = str(image.getchannel("A").getextrema())
                image.thumbnail((240, 136))
                image.save(pictures_dir / f"{name}.png")
        original_link = os.path.relpath(original, html_dir)
        thumb = (
            f"pictures/{name}.png"
            if Image is not None
            else original_link
        )
        links = [
            f'<a style="color:#93c5fd" href="{page_id:02d}-{page_name}.html">'
            f"{html.escape(page_name)}"
            + (f".{html.escape(obj)}" if obj != "page" else "")
            + "</a>"
            for page_id, page_name, obj in usage.get(name, [])
        ]
        used = ", ".join(links) or "unused"
        cards.append(
            "<figure style=\"display:inline-block;vertical-align:top;"
            "width:260px;margin:8px;padding:8px;background:#111827;"
            "border:1px solid #374151\">"
            f'<a href="{original_link}">'

            f"<img src=\"{thumb}\" style=\"width:240px;height:136px;"
            "object-fit:contain;background:#000\"></a>"
            f"<figcaption><strong>{name}</strong><br>{dims}, {mode}, alpha {alpha}"
            f"<br><small>{used}</small></figcaption></figure>"
        )
    body = (
        "<h1>Pictures</h1>"
        f"<p>{len(cards)} pictures. Click a thumbnail for the original.</p>"
        + "".join(cards)
    )
    path = html_dir / "pictures.html"
    path.write_text(page_shell("TFT pictures", body), encoding="utf-8")
    return path


def generate_lists(source: Path, html_dir: Path, app: dict) -> list[Path]:
    pages = app.get("pages", [])
    page_items = "".join(
        f'<li><a href="{page_id:02d}-{name}.html">{page_id}: {name}</a></li>'
        for page_id, name in enumerate(pages)
    )
    pages_html = html_dir / "pages.html"
    pages_html.write_text(
        page_shell("TFT pages", f"<h1>Pages</h1><ul>{page_items}</ul>"),
        encoding="utf-8",
    )

    animations = "".join(
        f"<li>{html.escape(path.name)} — {path.stat().st_size} bytes</li>"
        for path in sorted((source / "animations").glob("*"))
        if path.is_file()
    )
    animations_html = html_dir / "animations.html"
    animations_html.write_text(
        page_shell("TFT animations", f"<h1>Animations</h1><ul>{animations}</ul>"),
        encoding="utf-8",
    )

    fonts = "".join(
        f"<li>{html.escape(path.name)} — {path.stat().st_size} bytes</li>"
        for path in sorted((source / "fonts").glob("*"))
        if path.is_file()
    )
    fonts_html = html_dir / "fonts.html"
    fonts_html.write_text(
        page_shell("TFT fonts", f"<h1>Fonts</h1><ul>{fonts}</ul>"),
        encoding="utf-8",
    )

    app_text = html.escape((source / "app.toml").read_text(encoding="utf-8"))
    defaults_path = source / "defaults.toml"
    defaults_text = (
        html.escape(defaults_path.read_text(encoding="utf-8"))
        if defaults_path.exists()
        else ""
    )
    app_html = html_dir / "app.html"
    app_html.write_text(
        page_shell(
            "TFT app metadata",
            "<h1>App metadata</h1><h2>app.toml</h2><pre>"
            + app_text
            + "</pre><h2>defaults.toml</h2><pre>"
            + defaults_text
            + "</pre>",
        ),
        encoding="utf-8",
    )
    return [pages_html, animations_html, fonts_html, app_html]


def generate_listing(html_dir: Path, listing: Path) -> Path:
    text = listing.read_text(encoding="utf-8") if listing.exists() else "Not available."
    path = html_dir / "tft-listing.html"
    path.write_text(
        page_shell("TFT listing", "<h1>TFT listing</h1><pre>" + html.escape(text) + "</pre>"),
        encoding="utf-8",
    )
    return path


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
        for key in ("txt", "picc", "picc2", "pic"):
            if key in component:
                attrs[key] = component[key]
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
    pictures_url = os.path.relpath(source / "pictures", html_file.parent)
    command.extend(["--pictures-url", pictures_url])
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
    nxwright: str | None,
    tft: Path,
    out: Path,
    source_dir: Path | None,
    reuse_source: bool,
) -> int:
    source = source_dir or out / "source"
    if not reuse_source:
        if nxwright is None:
            raise SystemExit("nxwright is required unless --reuse-source is set")
        if source_dir is None:
            shutil.rmtree(source, ignore_errors=True)
        source.mkdir(parents=True, exist_ok=True)
        subprocess.run([nxwright, "decompile", str(tft), str(source)], check=True)

    if not (source / "app.toml").exists():
        raise SystemExit(f"Missing {source / 'app.toml'}")

    html_dir = out / "html"
    shutil.rmtree(html_dir, ignore_errors=True)
    html_dir.mkdir(parents=True, exist_ok=True)
    listings = out / "listings"
    listings.mkdir(parents=True, exist_ok=True)
    if not reuse_source:
        if nxwright is None:
            raise SystemExit("nxwright is required unless --reuse-source is set")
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
    app = tomllib.loads((source / "app.toml").read_text(encoding="utf-8"))
    picture_page = generate_pictures(source, html_dir, app)
    asset_pages = generate_lists(source, html_dir, app)
    listing_page = generate_listing(html_dir, listings / "tft-listing.txt")
    index = html_dir / "index.html"
    index.write_text(
        page_shell(
            "TFT pages",
            "<h1>TFT review</h1><ul>"
            "<li><a href=\"pages.html\">Pages</a></li>"
            "<li><a href=\"pictures.html\">Pictures with usage</a></li>"
            "<li><a href=\"animations.html\">Animations</a></li>"
            "<li><a href=\"fonts.html\">Fonts</a></li>"
            "<li><a href=\"app.html\">App metadata</a></li>"
            "<li><a href=\"tft-listing.html\">TFT listing</a></li>"
            "</ul><h2>Pages</h2><ul>" + "\n".join(links) + "</ul>",
        ),
        encoding="utf-8",
    )
    print(index)
    print(picture_page)
    for page in asset_pages:
        print(page)
    print(listing_page)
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
    parser.add_argument(
        "--reuse-source",
        action="store_true",
        help="skip nxwright and reuse --source-dir",
    )
    args = parser.parse_args()

    nxwright = None if args.reuse_source else _find_nxwright(args.nxwright)
    if args.all_pages:
        if args.page is not None:
            parser.error("do not pass a page with --all")
        return _render_all(
            nxwright,
            args.tft,
            args.output,
            args.source_dir,
            args.reuse_source,
        )

    if args.page is None:
        parser.error("pass a page, or use --all")
    if args.reuse_source:
        if not args.source_dir:
            parser.error("--reuse-source requires --source-dir")
        source = args.source_dir
        temporary = None
    elif args.source_dir:
        if nxwright is None:
            raise SystemExit("nxwright is required unless --reuse-source is set")
        source = args.source_dir
        source.mkdir(parents=True, exist_ok=True)
        subprocess.run([nxwright, "decompile", str(args.tft), str(source)], check=True)
        temporary = None
    else:
        if nxwright is None:
            raise SystemExit("nxwright is required unless --reuse-source is set")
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
