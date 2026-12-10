import unittest

from sv08maxpanel.messages import INFO, WARNING, Message
from sv08maxpanel.prompt import Prompt, PromptButton
from sv08maxpanel.ui.message_overlay import MessageOverlay
from sv08maxpanel.ui.prompt_overlay import PromptOverlay


class FakePanel:
    def __init__(self) -> None:
        self.sent: list[bytes] = []

    def send(self, data: bytes) -> bool:
        self.sent.append(data)
        return True


class OverlayTests(unittest.TestCase):
    def test_prompt_has_close_button(self):
        panel = FakePanel()
        overlay = PromptOverlay(panel)
        overlay.draw(
            Prompt(
                title="TEST",
                text=["Choose"],
                buttons=[PromptButton("ONE", "_ONE")],
                visible=True,
            )
        )
        self.assertEqual(overlay.handle_touch(440, 20), "__dismiss__")
        self.assertTrue(panel.sent)

    def test_message_modal_tap_anywhere_dismisses(self):
        panel = FakePanel()
        overlay = MessageOverlay(panel)
        overlay.draw(Message("Bad", WARNING, "Klipper", revision=1))
        self.assertTrue(overlay.handle_touch(20, 60))

    def test_info_banner_tap(self):
        panel = FakePanel()
        overlay = MessageOverlay(panel)
        overlay.draw(Message("Heating", INFO, revision=1))
        self.assertTrue(overlay.handle_touch(20, 240))


if __name__ == "__main__":
    unittest.main()
