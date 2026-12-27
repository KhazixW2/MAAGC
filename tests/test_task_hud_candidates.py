import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))

from action.fight.fight_processor import _recover_yearly_to_bigmap, preprocess_events
from action.zshg.task_hud_recognizer import HudTaskInfo, TaskHudRecognizer


class TaskHudCandidatesTests(unittest.TestCase):
    def test_same_icon_delivery_and_combat(self):
        # 雄月城任务板上两项委托都使用混战图标，第一项需要购买物资。
        first = SimpleNamespace(box=[34, 464, 74, 70])
        second = SimpleNamespace(box=[34, 925, 74, 70])
        match = SimpleNamespace(hit=True, best_result=first, filtered_results=[first, second])
        context = SimpleNamespace(run_recognition=lambda *args, **kwargs: match)
        hud = TaskHudRecognizer()
        hud.TASK_ICONS = ["Task/混战任务.png"]
        tasks = [
            HudTaskInfo(task_name="稀有物资", task_description="购买并送往暮角城",
                        task_level="55", action_text="接受", accept_button_box=[520, 720, 80, 50]),
            HudTaskInfo(task_name="大乱斗", task_description="将他们来个一网打尽",
                        task_level="55", action_text="接受", accept_button_box=[520, 1180, 80, 50]),
        ]
        with patch.object(hud, "recognize_task_info_by_icon", side_effect=tasks) as recognize:
            chosen = hud.recognize_and_get_best_task(context, None, max_level=120)
        self.assertEqual([call.args[-1] for call in recognize.call_args_list], [first.box, second.box])
        self.assertIs(chosen, tasks[1])

    def test_unavailable_high_level_task_does_not_hide_accept_button(self):
        hud = TaskHudRecognizer()
        tasks = [
            HudTaskInfo(task_name="甲", task_level="105", action_text="放弃",
                        accept_button_box=[520, 420, 80, 50]),
            HudTaskInfo(task_name="乙", task_level="85"),
            HudTaskInfo(task_name="丙", task_level="55", action_text="接受",
                        accept_button_box=[520, 860, 80, 50]),
        ]
        with patch.object(hud, "recognize_tasks", return_value=tasks):
            self.assertIs(hud.recognize_and_get_best_task(None, None), tasks[2])

    def test_stop_before_recovery_or_event_scan(self):
        context = SimpleNamespace(tasker=SimpleNamespace(stopping=True))
        with patch("action.fight.fight_processor.screencap") as capture:
            self.assertFalse(_recover_yearly_to_bigmap(context))
            self.assertFalse(preprocess_events(context))
            capture.assert_not_called()
