# SPDX-License-Identifier: MIT
"""SV08 Max stock-TFT page and widget IDs.

These numbers are the vendor TFT interface, not our UI names. Keep them here;
canvas/custom screens must not depend on them.
"""

PAGE_STARTING = 1
PAGE_WIFI = 8
PAGE_MAIN = 10
PAGE_TEMP_KEYPAD = 41
PAGE_FAN_LED = 67
# Legacy 2-row page; page 67 handles 0-4 fans with blank slots.
PAGE_FAN_LED_NO_CHAMBER = 77
PAGE_CHAMBER_TIP = 90

MAIN_NOZZLE_TEMP = 0
MAIN_BED_TEMP = 1
MAIN_LED = 2
MAIN_WIFI = 3
MAIN_CHAMBER_TEMP = 4

KEYPAD_BACK = 0
CHAMBER_TIP_YES = 0
WIFI_OK = 0
FAN_LED_CLOSE = 0
FAN_LED_SWITCH = 1

_COMPONENT_NAMES = {
    (PAGE_MAIN, MAIN_NOZZLE_TEMP): "main/nozzle_temp",
    (PAGE_MAIN, MAIN_BED_TEMP): "main/bed_temp",
    (PAGE_MAIN, MAIN_LED): "main/led",
    (PAGE_MAIN, MAIN_WIFI): "main/wifi",
    (PAGE_MAIN, MAIN_CHAMBER_TEMP): "main/chamber_temp",
    (PAGE_TEMP_KEYPAD, KEYPAD_BACK): "keypad/back",
    (PAGE_WIFI, WIFI_OK): "wifi/ok",
    (PAGE_FAN_LED, FAN_LED_CLOSE): "fan_led/close",
    (PAGE_FAN_LED, FAN_LED_SWITCH): "fan_led/switch",
    (PAGE_FAN_LED_NO_CHAMBER, FAN_LED_CLOSE): "fan_led_no_chamber/close",
    (PAGE_FAN_LED_NO_CHAMBER, FAN_LED_SWITCH): "fan_led_no_chamber/switch",
    (PAGE_CHAMBER_TIP, CHAMBER_TIP_YES): "chamber_tip/yes",
}


def describe_component(page_id: int, component: int) -> str:
    return _COMPONENT_NAMES.get(
        (page_id, component), f"page {page_id} widget {component}"
    )
