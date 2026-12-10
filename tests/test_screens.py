import unittest

from sv08maxpanel.compat.sv08max.pages import FanWidget, MainWidget, Page
from sv08maxpanel.config import UiConfig
from sv08maxpanel.moonraker.state import PrinterState
from sv08maxpanel.panel.protocol import TERM
from sv08maxpanel.screens.fan import FanScreen
from sv08maxpanel.screens.filament import FilamentScreen
from sv08maxpanel.screens.main import MainScreen
from sv08maxpanel.screens.operate import OperateScreen
from sv08maxpanel.screens.pause_tip import PauseTipScreen
from sv08maxpanel.screens.printing import PrintingScreen
from sv08maxpanel.screens.stop_confirm import StopConfirmScreen
from sv08maxpanel.screens.widgets import TftWriter
from sv08maxpanel.screens.wifi import WifiScreen


class FakePanel:
    def __init__(self) -> None:
        self.sent: list[bytes] = []

    def send(self, data: bytes) -> bool:
        self.sent.append(data)
        return True


class FakeContext:
    def __init__(self) -> None:
        self.pages: list[Page] = []
        self.gcode: list[str] = []
        self.return_target = Page.MAIN

    def show_page(self, page: Page) -> None:
        self.pages.append(page)

    def return_page(self) -> None:
        self.pages.append(self.return_target)

    def run_gcode(self, script: str) -> None:
        self.gcode.append(script)


class ScreenTests(unittest.TestCase):
    def setUp(self) -> None:
        self.panel = FakePanel()
        self.ctx = FakeContext()

    def test_main_temperature_keypad(self):
        state = PrinterState()
        screen = MainScreen(self.panel, state, UiConfig())
        self.assertTrue(screen.handle_component(MainWidget.NOZZLE_TEMP, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.TEMP_KEYPAD])
        self.assertIn(b'show.txt="0"', b"".join(self.panel.sent))

    def test_main_chamber_without_heater_opens_popup(self):
        screen = MainScreen(self.panel, PrinterState(), UiConfig())
        self.assertTrue(screen.handle_component(MainWidget.CHAMBER_TEMP, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.CHAMBER_TIP])

    def test_main_navigation_buttons(self):
        screen = MainScreen(self.panel, PrinterState(), UiConfig())
        screen.handle_component(MainWidget.LED, self.ctx)
        screen.handle_component(MainWidget.WIFI, self.ctx)
        self.assertEqual(self.ctx.pages, [Page.FAN_LED, Page.WIFI])

    def test_main_slider_clamps_bed(self):
        screen = MainScreen(self.panel, PrinterState(), UiConfig())
        self.assertTrue(screen.handle_slider(MainWidget.BED_TEMP, 500, self.ctx))
        self.assertEqual(
            self.ctx.gcode,
            ["SET_HEATER_TEMPERATURE HEATER=heater_bed TARGET=100"],
        )
        self.assertEqual(self.ctx.pages, [Page.MAIN])

    def test_fan_slider_and_light(self):
        state = PrinterState()
        state.fan_objects = ["fan", "fan_generic Chamber1"]
        state.fans = {"fan": 0.5, "fan_generic Chamber1": 0.25}
        state.led_object = "led Printer_Lights"
        screen = FanScreen(self.panel, state)
        self.assertTrue(screen.handle_slider(0, 75, self.ctx))
        self.assertTrue(screen.handle_slider(1, 50, self.ctx))
        self.assertTrue(screen.handle_component(FanWidget.SWITCH, self.ctx))
        self.assertEqual(
            self.ctx.gcode,
            [
                "M106 S191",
                "SET_FAN_SPEED FAN=Chamber1 SPEED=0.50",
                "SET_LED LED=Printer_Lights WHITE=1 SYNC=0 TRANSMIT=1",
            ],
        )

    def test_printing_dashboard(self):
        state = PrinterState()
        state.filename = "part.gcode"
        state.print_duration = 60.0
        state.total_duration = 120.0
        state.progress = 50.0
        state.print_speed = 600.0
        state.print_speed_factor = 1.0
        state.extruder.temperature = 210.0
        state.extruder.target = 215.0
        screen = PrintingScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b't0.txt="part.gcode"', sent)
        self.assertIn(b't2.txt="1m/2m"', sent)
        self.assertIn(b't4.txt="10mm/s"', sent)
        self.assertIn(b't6.txt="50%"', sent)
        self.assertIn(b"j0.val=50", sent)
        self.assertIn(b'text14.txt="210/"', sent)
        self.assertIn(b'text15.txt="215"', sent)
        self.assertIn(b'extruder_temp.txt="210/"', sent)
        self.assertIn(b'extru_target.txt="215"', sent)

    def test_printing_pause_stop(self):
        state = PrinterState()
        state.print_state = "printing"
        screen = PrintingScreen(self.panel, state)
        self.assertTrue(screen.handle_component(3, self.ctx))
        self.assertEqual(self.ctx.gcode, ["PAUSE"])
        state.print_state = "paused"
        screen.handle_component(3, self.ctx)
        self.assertEqual(self.ctx.gcode, ["PAUSE", "RESUME"])
        screen.handle_component(4, self.ctx)
        self.assertEqual(self.ctx.pages, [Page.IF_STOP])

    def test_printing_operate_and_filament_navigation(self):
        state = PrinterState()
        state.print_state = "printing"
        screen = PrintingScreen(self.panel, state)
        screen.handle_component(5, self.ctx)
        screen.handle_component(7, self.ctx)
        self.assertEqual(self.ctx.pages, [Page.OPERATE, Page.PAUSE_TIP])
        state.print_state = "paused"
        screen.handle_component(7, self.ctx)
        self.assertEqual(self.ctx.pages[-1], Page.PRINT_FILAMENT)

    def test_filament_actions_and_back(self):
        screen = FilamentScreen()
        self.assertTrue(screen.handle_component(5, self.ctx))
        self.assertTrue(screen.handle_component(6, self.ctx))
        self.assertTrue(screen.handle_component(7, self.ctx))
        self.assertTrue(screen.handle_component(8, self.ctx))
        self.assertEqual(
            self.ctx.gcode,
            ["LOAD_FILAMENT", "UNLOAD_FILAMENT", "BUFFER_LONG_UNLOAD_FILAMENT"],
        )
        self.assertEqual(self.ctx.pages, [Page.MAIN])

    def test_operate_controls(self):
        state = PrinterState()
        state.flow_factor = 1.0
        state.print_speed_factor = 1.0
        screen = OperateScreen(self.panel, state)
        screen.handle_component(1, self.ctx)
        screen.handle_component(4, self.ctx)
        screen.handle_component(6, self.ctx)
        screen.handle_component(10, self.ctx)
        screen.handle_component(13, self.ctx)
        self.assertEqual(
            self.ctx.gcode,
            [
                "SET_GCODE_OFFSET Z_ADJUST=+0.01 MOVE=1",
                "M221 S99",
                "M220 S101",
            ],
        )

    def test_operate_back_and_pause_tip(self):
        self.assertTrue(OperateScreen(self.panel, PrinterState()).handle_component(0, self.ctx))
        self.assertTrue(PauseTipScreen().handle_component(0, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.MAIN, Page.MAIN])

    def test_stop_confirmation(self):
        screen = StopConfirmScreen()
        self.assertTrue(screen.handle_component(0, self.ctx))
        self.assertEqual(self.ctx.gcode, ["CANCEL_PRINT"])
        self.assertEqual(self.ctx.pages, [Page.MAIN])
        self.assertTrue(screen.handle_component(1, self.ctx))

    def test_printing_fan_hotspot(self):
        screen = PrintingScreen(self.panel, PrinterState())
        self.assertTrue(screen.handle_component(2, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.FAN_LED])

    def test_printing_temperature_slider(self):
        state = PrinterState()
        screen = PrintingScreen(self.panel, state)
        self.assertTrue(screen.handle_slider(0, 250, self.ctx))
        self.assertEqual(
            self.ctx.gcode,
            ["SET_HEATER_TEMPERATURE HEATER=extruder TARGET=250"],
        )
        self.assertEqual(self.ctx.pages, [Page.MAIN])

    def test_wifi_ok_returns_main(self):
        screen = WifiScreen(self.panel)
        self.assertTrue(screen.handle_component(0, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.MAIN])

    def test_writer_caches_and_resets(self):
        writer = TftWriter(self.panel)
        writer.text("t0", "hello")
        writer.text("t0", "hello")
        self.assertEqual(len(self.panel.sent), 1)
        writer.reset()
        writer.text("t0", "hello")
        self.assertEqual(len(self.panel.sent), 2)
        self.assertTrue(self.panel.sent[0].endswith(TERM))


if __name__ == "__main__":
    unittest.main()
