"""Check both socket signs independently and reject unverified saved progress."""

import unittest

from battery_quest.meter_bay import dock_polarity
from battery_quest.meter_bay.bench_drafts import restore, snapshot
from battery_quest.meter_bay.bench_session import Experiment
from battery_quest.meter_bay.bench_board import pad


class DockPolarityTests(unittest.TestCase):
    def test_two_independent_layout_bits_and_both_probe_orders(self):
        for layout, expected in enumerate(((-5, 5), (5, 5), (-5, -5), (5, -5))):
            for pad_order in (False, True):
                with self.subTest(layout=layout, reverse=pad_order):
                    first, second = (list(socket.contacts[::(-1 if pad_order else 1)])
                                     for socket in dock_polarity.SOCKETS)
                    snapshot_data = dock_polarity.DockPolarity(layout).capture()
                    snapshot_data.update(checked=[[first, expected[0] // 5]], tips=second,
                                         prediction=expected[1] // 5, tested=True)
                    trial = dock_polarity.DockPolarity.from_record(snapshot_data)
                    self.assertTrue(trial.ready)
                    self.assertEqual(trial.dock_voltage, expected[1])
                    self.assertEqual(trial.reading, expected[1] if pad_order else -expected[1])
                    self.assertEqual(trial.capture(), snapshot_data)

    def test_restore_retains_a_failed_prediction_but_rejects_a_false_receipt(self):
        trial = dock_polarity.DockPolarity(1)
        saved = trial.capture()
        saved.update(tips=["A", "B"], prediction=-1, tested=True)
        wrong = dock_polarity.DockPolarity.from_record(saved)
        self.assertTrue(wrong.tested)
        self.assertFalse(wrong.correct)
        self.assertEqual((wrong.readings, wrong.feedback), (0, "Prediction missed. The plug’s + pin lands on the square."))
        for invalid in ({"checked": [[['A', 'B'], -1]]}, {"active": True}, {"layout": 4},
                        {"tips": ["AB", "B"]}, {"tips": ["A", "A"]}, {"tips": ["C", "D"]},
                        {"prediction": None}, {"prediction": True}):
            with self.subTest(change=invalid):
                self.assertIsNone(dock_polarity.DockPolarity.from_record({**saved, **invalid}))

    def test_damaged_socket_receipt_keeps_both_worked_readings(self):
        session = Experiment(dock_polarity.LEVEL)
        session.red, session.black = pad("A"), pad("B")
        session.log()
        session.advance()
        session.red, session.black = pad("B"), pad("A")
        session.log()
        draft = snapshot(session, dock_polarity.SCREEN)
        invalid = dock_polarity.DockPolarity(0).capture()
        invalid["checked"] = [[['A', 'B'], 1]]  # Pump socket is actually negative in layout 0.
        draft[dock_polarity.SCREEN] = invalid
        restored, screen = restore(dock_polarity.LEVEL, draft)
        self.assertEqual((screen, restored.logged, restored.history), ("bench", True, ["5.00 V", "-5.00 V"]))
