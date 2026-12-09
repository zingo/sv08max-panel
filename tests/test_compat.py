import unittest

from sv08maxpanel.compat.sv08max.pages import (
    CHAMBER_TIP_YES,
    FAN_LED_SWITCH,
    MAIN_NOZZLE_TEMP,
    PAGE_CHAMBER_TIP,
    PAGE_FAN_LED,
    PAGE_MAIN,
    describe_component,
)
from sv08maxpanel.screens.fan import fan_label


class CompatTests(unittest.TestCase):
    def test_known_component_name(self):
        self.assertEqual(
            describe_component(PAGE_MAIN, MAIN_NOZZLE_TEMP), "main/nozzle_temp"
        )
        self.assertEqual(
            describe_component(PAGE_CHAMBER_TIP, CHAMBER_TIP_YES),
            "chamber_tip/yes",
        )
        self.assertEqual(
            describe_component(PAGE_FAN_LED, FAN_LED_SWITCH),
            "fan_led/switch",
        )

    def test_unknown_component_name(self):
        self.assertEqual(describe_component(99, 77), "page 99 widget 77")

    def test_fan_labels(self):
        self.assertEqual(fan_label("fan"), "Nozzle Fan")
        self.assertEqual(fan_label("fan_generic Chamber1"), "Chamber1")
        self.assertEqual(fan_label(None), "")


if __name__ == "__main__":
    unittest.main()
