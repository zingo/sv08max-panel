import unittest

from sv08maxpanel.compat.sv08max.pages import (
    CHAMBER_TIP_YES,
    MAIN_NOZZLE_TEMP,
    PAGE_CHAMBER_TIP,
    PAGE_MAIN,
    describe_component,
)


class CompatTests(unittest.TestCase):
    def test_known_component_name(self):
        self.assertEqual(
            describe_component(PAGE_MAIN, MAIN_NOZZLE_TEMP), "main/nozzle_temp"
        )
        self.assertEqual(
            describe_component(PAGE_CHAMBER_TIP, CHAMBER_TIP_YES),
            "chamber_tip/yes",
        )

    def test_unknown_component_name(self):
        self.assertEqual(describe_component(99, 77), "page 99 widget 77")


if __name__ == "__main__":
    unittest.main()
