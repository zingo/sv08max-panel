"""Compatibility-mode Wi-Fi/IP popup."""

from __future__ import annotations

import time
from typing import Dict

from ..compat.sv08max.objects import WIFI_ETH, WIFI_WLAN
from ..panel.protocol import text, text_lines
from ..panel.serial import Panel
from ..system_info import ethernet_link, interface_ipv4, wifi_signal, wifi_ssid


class WifiScreen:
    def __init__(self, panel: Panel) -> None:
        self.panel = panel
        self._last: Dict[str, str] = {}
        self._last_update = 0.0

    def reset(self) -> None:
        self._last.clear()
        self._last_update = 0.0

    def update(self) -> None:
        now = time.monotonic()
        if now - self._last_update < 1.0:
            return
        self._last_update = now
        eth_ip = interface_ipv4("eth0")
        wlan_ip = interface_ipv4("wlan0")
        ssid = wifi_ssid()
        link = ethernet_link("eth0")
        eth_lines = []
        if eth_ip:
            eth_lines.append(f"ETH IP: {eth_ip}")
            if link:
                eth_lines.append(link)
        if wlan_ip:
            signal = wifi_signal()
            suffix = f" ({signal})" if signal else ""
            wlan_lines = [f"WLAN IP: {wlan_ip}{suffix}"]
        else:
            wlan_lines = ["WLAN IP: -"]
        wlan_lines.append(f"SSID: {ssid}")

        width = max(len(line) for line in eth_lines + wlan_lines)
        if eth_lines:
            self._set_lines(WIFI_ETH, [line.ljust(width) for line in eth_lines])
        else:
            self._set_text(WIFI_ETH, "")
        self._set_lines(WIFI_WLAN, [line.ljust(width) for line in wlan_lines])

    def _set_text(self, obj: str, value: str) -> None:
        if self._last.get(obj) == value:
            return
        if self.panel.send(text(obj, value)):
            self._last[obj] = value

    def _set_lines(self, obj: str, lines: list[str]) -> None:
        value = "\n".join(lines)
        if self._last.get(obj) == value:
            return
        if self.panel.send(text_lines(obj, lines)):
            self._last[obj] = value
