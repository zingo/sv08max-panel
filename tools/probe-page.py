#!/usr/bin/env python3
"""Probe a TJC page for object names, text, values, and button attributes."""

from __future__ import annotations

import argparse
import json
import time
from typing import Iterable

import serial

TERM = b"\xff\xff\xff"


def _read(ser: serial.Serial, timeout: float) -> bytes:
    deadline = time.monotonic() + timeout
    out = bytearray()
    while time.monotonic() < deadline:
        waiting = ser.in_waiting
        if waiting:
            out.extend(ser.read(waiting))
            deadline = time.monotonic() + max(0.05, timeout / 4)
        else:
            time.sleep(0.01)
    return bytes(out)


def _query(ser: serial.Serial, command: str, timeout: float) -> bytes:
    ser.write(command.encode("utf-8") + TERM)
    return _read(ser, timeout)


def _valid(data: bytes) -> bool:
    return bool(data) and data[0] != 0x1A


def _text(data: bytes) -> str:
    if data.startswith(b"p"):
        return data[1:-3].decode("utf-8", "replace")
    return ""


def _number(data: bytes) -> int | None:
    if len(data) >= 4 and data[0] == 0x71:
        return data[1] | (data[2] << 8)
    return None


def _component_event(data: bytes) -> dict[str, int] | None:
    offset = data.find(b"\x65")
    if offset < 0 or len(data) < offset + 5:
        return None
    return {
        "page": data[offset + 1],
        "component": data[offset + 2],
        "pressed": int(data[offset + 3] == 0x01),
    }


def _candidate_names(
    max_index: int, prefixes: Iterable[str]
) -> Iterable[str]:
    for prefix in prefixes:
        for index in range(max_index + 1):
            yield f"{prefix}{index}"
    yield from (
        "extruder_temp",
        "hot_bed_temp",
        "chamber_temp",
        "extru_target",
        "bed_target",
        "chamber_target",
        "print_state",
        "print_time",
        "progress",
        "filename",
        "time",
        "state",
        "status",
        "message",
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("page", type=int)
    parser.add_argument("--name", action="append", default=[])
    parser.add_argument("--text-id", action="append", default=[])
    parser.add_argument("--text-ids", help="comma-separated text object names")
    parser.add_argument("--max-index", type=int, default=30)
    parser.add_argument("--prefix", action="append", default=[])
    parser.add_argument("--timeout", type=float, default=0.05)
    parser.add_argument("--attr", action="append", default=[])
    parser.add_argument("--raw", action="store_true")
    parser.add_argument("--click-id", action="append", type=int, default=[])
    parser.add_argument(
        "--click-scan",
        help="scan component IDs, e.g. 0-32; this triggers local button actions",
    )
    args = parser.parse_args()

    attributes = args.attr or [
        "txt", "val", "id", "picc", "picc2", "x", "y", "w", "h", "vis", "tsw"
    ]
    prefixes = args.prefix or [
        "t", "n", "b", "button", "j", "h", "s", "q", "m", "x", "y", "sw"
    ]
    text_ids = list(args.text_id)
    if args.text_ids:
        text_ids.extend(item.strip() for item in args.text_ids.split(",") if item.strip())
    names = list(
        dict.fromkeys(
            [*_candidate_names(args.max_index, prefixes), *args.name, *text_ids]
        )
    )

    ser = serial.Serial("/dev/ttyS4", 115200, timeout=0.1)
    time.sleep(0.2)
    _read(ser, 0.2)
    _query(ser, "bkcmd=3", args.timeout)
    _query(ser, f"page {args.page}", 0.6)

    found: dict[str, dict[str, object]] = {}
    for name in names:
        values: dict[str, object] = {}
        for attribute in ("txt", "val"):
            data = _query(ser, f"get {name}.{attribute}", args.timeout)
            if not _valid(data):
                continue
            if attribute == "txt":
                values[attribute] = _text(data)
            else:
                number = _number(data)
                values[attribute] = data.hex() if args.raw or number is None else number
        if not values:
            continue
        for attribute in attributes:
            if attribute in values:
                continue
            data = _query(ser, f"get {name}.{attribute}", args.timeout)
            if not _valid(data):
                continue
            number = _number(data)
            values[attribute] = data.hex() if args.raw or number is None else number
        found[name] = values

    click_ids = list(args.click_id)
    if args.click_scan:
        start, end = args.click_scan.split("-", 1)
        click_ids.extend(range(int(start), int(end) + 1))

    clicks: dict[str, dict[str, object]] = {}
    for component in click_ids:
        _query(ser, f"page {args.page}", 0.4)
        _query(ser, f"click {component},1", args.timeout)
        press = _read(ser, args.timeout)
        _query(ser, f"click {component},0", args.timeout)
        release = _read(ser, args.timeout)
        event = _component_event(press)
        if event is not None:
            clicks[str(component)] = {
                "event": event,
                "release": _component_event(release),
            }
        elif press or release:
            clicks[str(component)] = {
                "press_raw": press.hex(),
                "release_raw": release.hex(),
            }

    _query(ser, "page 10", 0.3)
    ser.close()
    print(
        json.dumps(
            {
                "page": args.page,
                "width": 480,
                "height": 272,
                "objects": found,
                "clicks": clicks,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
