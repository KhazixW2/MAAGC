import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from action.fight import fight_processor as fp
from action.zshg import marry


class YearlyCalendarTests(unittest.TestCase):
    def simulate(self, count, readings, actions, advances=()):
        data = {"YearlyTaskMonths": {"recognition": {"param": {"expected": [str(count)]}}}}
        context = SimpleNamespace(tasker=SimpleNamespace(stopping=False), get_node_data=data.get)
        with (
            patch.object(fp, "_recover_yearly_to_bigmap", return_value=True),
            patch.object(fp, "check_current_month", side_effect=readings),
            patch.object(fp, "process_single_month", side_effect=actions) as process,
            patch.object(fp, "_wait_for_month_advance", side_effect=advances),
            patch.object(fp.time, "sleep"),
        ):
            result = fp.YearlyTaskProcessor().run(context, None)
        return result.success, process.call_count

    def test_walk_then_battle_crosses_year(self):
        self.assertEqual(self.simulate(2, [12, 1, 1], [False, True], [2]), (True, 2))

    def test_no_extra_battle_after_recovery(self):
        self.assertEqual(self.simulate(1, [9, 9, 10], [False, False]), (True, 2))

    def test_no_progress_is_bounded(self):
        self.assertEqual(self.simulate(1, [9, 9, 9], [False, False]), (False, 2))

    def test_two_month_advance_is_counted_once(self):
        self.assertEqual(self.simulate(2, [11], [True], [1]), (True, 1))

    def test_reject_backward_reading(self):
        self.assertEqual(self.simulate(60, [9], [True], [8]), (False, 1))

    def test_sixty_months_including_recovered_battle(self):
        months = [(8 + i) % 12 + 1 for i in range(61)]
        self.assertEqual(
            self.simulate(60, months[:1] + months[1:2] + months[1:-1],
                          [False] + [True] * 59, months[2:]),
            (True, 60),
        )

    def test_missing_age_is_not_eligible(self):
        for text in ("", "年龄", "年龄45", "年龄22"):
            context = SimpleNamespace(run_task=lambda node: None)
            result = SimpleNamespace(hit=bool(text), best_result=SimpleNamespace(text=text))
            with self.subTest(text=text), patch.object(marry, "recognize", return_value=result):
                self.assertEqual(marry.MarryProcessor()._check_and_filter_by_age(context),
                                 text == "年龄22")
