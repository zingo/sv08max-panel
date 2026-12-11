#!/usr/bin/env python3
"""Render probe-page JSON as an SVG/HTML UI map."""

from __future__ import annotations

import argparse
import base64
import html
import json
from pathlib import Path
from typing import Any

COLORS = {
    "b": "#4f8cff",
    "t": "#4caf50",
    "n": "#ff9800",
    "j": "#ab47bc",
    "h": "#26c6da",
    "s": "#8d6e63",
}


def _color(name: str) -> str:
    for prefix, color in COLORS.items():
        if name.startswith(prefix):
            return color
    return "#607d8b"


def _num(attrs: dict[str, Any], key: str) -> int | None:
    value = attrs.get(key)
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value, 16)
        except ValueError:
            return None
    return None


def _esc(value: object) -> str:
    return html.escape(str(value))


def _label(attrs: dict[str, Any]) -> str:
    text = attrs.get("txt", "")
    value = attrs.get("val")
    bits = [str(text)] if text else []
    if value is not None:
        bits.append(f"val={value}")
    return " | ".join(bits)


def _background_uri(path: Path | None) -> str:
    if path is None:
        return ""
    suffix = path.suffix.lower()
    media = "image/jpeg" if suffix in (".jpg", ".jpeg") else "image/png"
    return f"data:{media};base64,{base64.b64encode(path.read_bytes()).decode()}"


def _picture_href(pictures_url: str, value: object) -> str:
    return f"{pictures_url.rstrip('/')}/{html.escape(str(value))}.png"


def _state_image(
    name: str,
    attrs: dict[str, Any],
    pictures_url: str,
    picture_key: str,
    css_class: str,
    clip_id: str,
) -> list[str]:
    picture = attrs.get(picture_key)
    x = _num(attrs, "x")
    y = _num(attrs, "y")
    w = _num(attrs, "w")
    h = _num(attrs, "h")
    if not picture or x is None or y is None or w is None or h is None:
        return []
    return [
        f'<g class="{css_class}">',
        f'<image href="{_picture_href(pictures_url, picture)}" '
        f'x="0" y="0" width="480" height="272" clip-path="url(#{clip_id})"/>',
        "</g>",
    ]


def _state_overlay(
    name: str,
    attrs: dict[str, Any],
    pictures_url: str,
    clip_id: str,
) -> list[str]:
    x = _num(attrs, "x")
    y = _num(attrs, "y")
    w = _num(attrs, "w")
    h = _num(attrs, "h")
    if x is None or y is None or w is None or h is None:
        return []
    picc = attrs.get("picc")
    picc2 = attrs.get("picc2")
    if not picc and not picc2:
        return []
    label = f"{name}: picc={picc or '-'}, picc2={picc2 or '-'}"
    parts = [
        f'<clipPath id="{clip_id}"><rect x="{x}" y="{y}" width="{w}" height="{h}"/></clipPath>',
        '<g class="state">',
        f'<title>{_esc(label)}</title>',
    ]
    parts.extend(_state_image(name, attrs, pictures_url, "picc", "normal", clip_id))
    parts.extend(_state_image(name, attrs, pictures_url, "picc2", "alternate", clip_id))
    parts.append(
        f'<rect class="hit" x="{x}" y="{y}" width="{w}" height="{h}" '
        'fill="transparent" pointer-events="all"/>'
    )
    parts.append("</g>")
    return parts


def render_svg(
    data: dict[str, Any],
    width: int = 480,
    height: int = 272,
    background: Path | None = None,
    pictures_url: str = "",
    background_url: str = "",
) -> str:
    objects = data.get("objects", {})
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width * 2}" height="{height * 2}">',
    ]
    background_uri = _background_uri(background)
    if background_url:
        parts.append(
            f'<image href="{background_url}" x="0" y="0" width="{width}" height="{height}"/>'
        )
    elif background_uri:
        parts.append(
            f'<image href="{background_uri}" x="0" y="0" width="{width}" height="{height}"/>'
        )
    else:
        parts.append('<rect width="100%" height="100%" fill="#111827"/>')
    parts.append('<g stroke="#243244" stroke-width="0.5">')
    for gx in range(0, width, 50):
        parts.append(f'<line x1="{gx}" y1="0" x2="{gx}" y2="{height}"/>')
    for gy in range(0, height, 50):
        parts.append(f'<line x1="0" y1="{gy}" x2="{width}" y2="{gy}"/>')
    parts.append("</g>")

    if pictures_url:
        for name, attrs in sorted(objects.items()):
            if isinstance(attrs, dict):
                parts.extend(
                    _state_overlay(
                        name, attrs, pictures_url, f"clip-{html.escape(name)}"
                    )
                )

    skipped: list[str] = []
    for name, attrs in sorted(objects.items()):
        if not isinstance(attrs, dict):
            continue
        x = _num(attrs, "x")
        y = _num(attrs, "y")
        w = _num(attrs, "w")
        h = _num(attrs, "h")
        if x is None or y is None or w is None or h is None:
            skipped.append(name)
            continue
        if w <= 0 or h <= 0:
            skipped.append(name)
            continue
        color = _color(name)
        has_states = bool(attrs.get("picc") or attrs.get("picc2"))
        stroke = "#f59e0b" if has_states else color
        dash = ' stroke-dasharray="4 2"' if has_states else ""
        ident = attrs.get("id")
        detail = _label(attrs)
        parts.append('<g class="map-object" pointer-events="none">')
        parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" '
            f'fill="{stroke}" fill-opacity="0.18" stroke="{stroke}" '
            f'stroke-width="1"{dash}/>'
        )
        parts.append(
            f'<text x="{x + 2}" y="{y + 9}" fill="{stroke}" font-size="7" '
            f'font-family="monospace">{_esc(name)}'
            f'{" IMG" if has_states else ""}</text>'
        )
        if ident is not None:
            parts.append(
                f'<text x="{x + w - 2}" y="{y + 9}" text-anchor="end" '
                f'fill="{color}" font-size="6" font-family="monospace">#{_esc(ident)}</text>'
            )
        if detail:
            parts.append(
                f'<text x="{x + 2}" y="{y + h - 3}" fill="#d1d5db" font-size="6" '
                f'font-family="monospace">{_esc(detail[:40])}</text>'
            )
        parts.append(f"<title>{_esc(json.dumps(attrs, ensure_ascii=False))}</title>")
        parts.append("</g>")
    parts.append("</svg>")
    if skipped:
        parts.append(
            f'<p style="color:#9ca3af">No geometry: {_esc(", ".join(skipped))}</p>'
        )
    return "\n".join(parts)


def render_html(
    data: dict[str, Any],
    width: int = 480,
    height: int = 272,
    background: Path | None = None,
    pictures_url: str = "",
) -> str:
    page = data.get("page", "?")
    svg = render_svg(data, width, height, background, pictures_url)
    states = []
    variants = set()
    for name, attrs in sorted(data.get("objects", {}).items()):
        if not isinstance(attrs, dict):
            continue
        if "picc" not in attrs and "picc2" not in attrs:
            continue
        states.append(
            f"<li><strong>{_esc(name)}</strong>: "
            f"picc={_esc(attrs.get('picc', '-'))}, "
            f"picc2={_esc(attrs.get('picc2', '-'))}</li>"
        )
        for key in ("picc", "picc2"):
            picture = attrs.get(key)
            if picture:
                variants.add(str(picture))
    variant_html = ""
    if pictures_url and variants:
        figures = []
        for picture in sorted(variants):
            variant_svg = render_svg(
                data, background_url=_picture_href(pictures_url, picture)
            )
            figures.append(
                '<figure style="margin:0 0 20px">'
                f'<figcaption><strong>{_esc(picture)}</strong></figcaption>'
                f'<a href="{_picture_href(pictures_url, picture)}">{variant_svg}</a>'
                '</figure>'
            )
        variant_html = (
            "<h2>Picture variants</h2>"
            "<p>Full page as stored for each picture used by this page.</p>"
            + "".join(figures)
        )
    state_list = (
        "<h2>Picture states</h2><ul>" + "".join(states) + "</ul>"
        if states
        else "<p>No component picture states.</p>"
    ) + variant_html
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Page {_esc(page)} map</title>
<style>
body {{ margin: 24px; background: #0b1120; color: #e5e7eb; font-family: sans-serif; }}
h1 {{ font-size: 20px; }}
svg {{ border: 1px solid #374151; max-width: 100%; height: auto; }}
.legend {{ color: #9ca3af; font-size: 13px; }}
.state {{ cursor: pointer; }}
.state .alternate {{ display: none; }}
.state:hover .normal, .state.selected .normal {{ display: none; }}
.state:hover .alternate, .state.selected .alternate {{ display: block; }}
</style></head><body>
<h1>Page {_esc(page)} — object map</h1>
<p class="legend">Hover a box for its full attributes. Blue/green/orange/purple/cyan
boxes are normal components; orange dashed “IMG” boxes have picture states —
hover to preview the alternate picture, click to toggle it. State names are
listed below.</p>
{svg}
{state_list}
<script>
document.querySelectorAll('.state').forEach(function (group) {{
  group.addEventListener('click', function (event) {{
    event.preventDefault();
    group.classList.toggle('selected');
  }});
}});
</script>
</body></html>
"""


def render_ascii(data: dict[str, Any], cols: int = 120) -> str:
    width = int(data.get("width", 480))
    height = int(data.get("height", 272))
    cols = max(40, cols)
    rows = max(12, int(cols * height / width * 0.5))
    canvas = [[" " for _ in range(cols)] for _ in range(rows)]

    def put(x: int, y: int, text: str) -> None:
        for index, char in enumerate(text):
            if 0 <= x + index < cols and 0 <= y < rows:
                canvas[y][x + index] = char

    objects = data.get("objects", {})
    drawable = []
    skipped = []
    for name, attrs in objects.items():
        if not isinstance(attrs, dict):
            continue
        x = _num(attrs, "x")
        y = _num(attrs, "y")
        w = _num(attrs, "w")
        h = _num(attrs, "h")
        if x is None or y is None or w is None or h is None or w <= 0 or h <= 0:
            skipped.append(name)
            continue
        drawable.append((w * h, name, attrs, x, y, w, h))

    for _, name, attrs, x, y, w, h in sorted(drawable, reverse=True):
        left = max(0, min(cols - 1, round(x / width * cols)))
        right = max(left + 1, min(cols - 1, round((x + w) / width * cols) - 1))
        top = max(0, min(rows - 1, round(y / height * rows)))
        bottom = max(top + 1, min(rows - 1, round((y + h) / height * rows) - 1))
        put(left, top, "+" + "-" * max(0, right - left - 1) + "+")
        for row in range(top + 1, bottom):
            put(left, row, "|")
            put(right, row, "|")
        put(left, bottom, "+" + "-" * max(0, right - left - 1) + "+")
        label = name
        if "id" in attrs:
            label += f"#{attrs['id']}"
        if right - left > len(label) + 1:
            put(left + 1, top + 1, label)

    header = f"Page {data.get('page', '?')} map ({width}x{height}), ASCII {cols}x{rows}"
    lines = [header, "=" * len(header)]
    lines.extend("".join(row).rstrip() for row in canvas)
    if skipped:
        lines.append("")
        lines.append("No geometry: " + ", ".join(sorted(skipped)))
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--width", type=int, default=480)
    parser.add_argument("--height", type=int, default=272)
    parser.add_argument("--svg", action="store_true", help="write standalone SVG")
    parser.add_argument("--background", type=Path, help="background PNG/JPEG")
    parser.add_argument("--pictures-url", default="")
    parser.add_argument("--ascii", action="store_true", help="render an ASCII map")
    parser.add_argument("--cols", type=int, default=120)
    args = parser.parse_args()

    data = json.loads(args.input.read_text(encoding="utf-8"))
    if args.ascii:
        output = render_ascii(data, args.cols)
        if args.output:
            args.output.write_text(output + "\n", encoding="utf-8")
            print(args.output)
        else:
            print(output)
        return 0
    if args.svg:
        output = render_svg(
            data, args.width, args.height, args.background, args.pictures_url
        )
        suffix = ".svg"
    else:
        output = render_html(
            data, args.width, args.height, args.background, args.pictures_url
        )
        suffix = ".html"
    if args.output:
        args.output.write_text(output, encoding="utf-8")
        print(args.output)
    else:
        stem = args.input.with_suffix("")
        target = stem.with_suffix(suffix)
        target.write_text(output, encoding="utf-8")
        print(target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
