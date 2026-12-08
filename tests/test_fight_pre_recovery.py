import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))

from action.fight import fight_utils  # noqa: E402


_IMG = numpy.zeros((4, 4, 3), dtype=numpy.uint8)


class _Job:
    def __init__(self, succeeded=True):
        self.succeeded = succeeded

    def wait(self):
        return self

    def get(self):
        # 截图必须是 uint8 的 numpy 数组：utils.screen.screencap 会校验类型，
        # 假的 object() 会被当成「截图失效」而不是一次成功的截图。
        return numpy.zeros((4, 4, 3), dtype=numpy.uint8)


class _Controller:
    def post_screencap(self):
        return _Job()

    def post_click(self, x, y):
        return _Job()


class _Context:
    """按节点名控制识别/执行结果的最小上下文。"""

    def __init__(self, hits=None, failed_tasks=()):
        self.hits = hits or {}
        self.failed_tasks = set(failed_tasks)
        self.tasks = []
        self.tasker = SimpleNamespace(controller=_Controller(), stopping=False)

    def run_recognition(self, node, img=None, pipeline_override=None):
        hit = self.hits.get(node, False)
        return SimpleNamespace(
            hit=hit,
            all_results=[],
            best_result=SimpleNamespace(box=[0, 788, 36, 33]) if hit else None,
        )

    def run_task(self, node, pipeline_override=None):
        self.tasks.append(node)
        succeeded = node not in self.failed_tasks
        return SimpleNamespace(status=SimpleNamespace(succeeded=succeeded))


class FightPreRecoveryTest(unittest.TestCase):
    def test_abandons_task_when_quick_location_icon_missing(self):
        """快速定位图标找不到时，放弃已接取任务让下一轮重新接取。"""
        context = _Context(hits={"UI_TaskPannelPageClose": True})

        with (
            patch("utils.screen.screencap", lambda ctx: _IMG),
            patch.object(fight_utils, "time", SimpleNamespace(sleep=lambda *_: None)),
            patch.object(fight_utils, "abandon_noncombat_accepted_task") as abandon,
        ):
            self.assertFalse(fight_utils._process_pre(context))

        abandon.assert_called_once_with(context, force=True)
        self.assertIn("FindCityTask_SwipeUp", context.tasks)

    def test_abandons_task_when_detail_does_not_open(self):
        """任务详情打不开（已接取任务定位不到标记）时同样放弃。"""
        context = _Context(
            hits={
                "UI_TaskPannelPageClose": True,
                "TaskQuickLocation": True,
            },
            failed_tasks=("TaskDetailFight",),
        )

        with (
            patch("utils.screen.screencap", lambda ctx: _IMG),
            patch.object(fight_utils, "time", SimpleNamespace(sleep=lambda *_: None)),
            patch.object(fight_utils, "abandon_noncombat_accepted_task") as abandon,
        ):
            self.assertFalse(fight_utils._process_pre(context))

        abandon.assert_called_once_with(context, force=True)

    def test_no_abandon_when_battle_entry_found(self):
        """正常路径不触发放弃。"""
        context = _Context(
            hits={
                "UI_TaskPannelPageClose": True,
                "TaskQuickLocation": True,
            }
        )

        with (
            patch("utils.screen.screencap", lambda ctx: _IMG),
            patch.object(fight_utils, "time", SimpleNamespace(sleep=lambda *_: None)),
            patch.object(fight_utils, "abandon_noncombat_accepted_task") as abandon,
        ):
            self.assertTrue(fight_utils._process_pre(context))

        abandon.assert_not_called()


if __name__ == "__main__":
    unittest.main()
