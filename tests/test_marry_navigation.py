import json
import re
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))

import action.zshg.marry as marry  # noqa: E402

# 假的截图：识别只按节点名匹配，画面本身只要是合法的 uint8 数组即可
_IMG = numpy.zeros((4, 4, 3), dtype=numpy.uint8)

PIPELINE = json.loads(
    (ROOT / "assets" / "resource" / "base" / "pipeline" / "marry.json").read_text(
        encoding="utf-8"
    )
)
TITLE_ROI = [167, 0, 421, 75]

SCREEN_TITLES = {
    "map": "C.E.1397",
    "list": "城堡",
    "hall": "城堡主厅",
    "marry": "联姻",
}


def _expected_patterns(node):
    """取 pipeline 里节点真实的 expected（可能是字符串或列表）。"""
    expected = PIPELINE[node].get("expected")
    if expected is None:
        return []
    return [expected] if isinstance(expected, str) else list(expected)


def _matches(node, texts):
    """复刻 MaaFramework OCR 的语义：expected 在某个文本框里正则搜索命中。"""
    return any(
        re.search(pattern, text) for text in texts for pattern in _expected_patterns(node)
    )


class FakeMarryContext:
    """模拟「大地图 / 城堡列表 / 城堡主厅 / 联姻界面」四态的最小上下文。

    识别语义直接取自 marry.json：节点命中 = 它的 expected 在该 ROI 能看到的文本里
    正则搜索成功。这样 pipeline 里 expected 写错（例如「城堡」误命中「城堡主厅」）
    会被测试直接抓出来，而不是被替身自己的假语义掩盖。
    """

    def __init__(self, screen="map", hall_reachable=True):
        self.screen = screen
        self.hall_reachable = hall_reachable
        self.scrolled = False
        self.tasks = []
        # 有界轮询要看这个标志才能提前退出
        self.tasker = SimpleNamespace(stopping=False)

    def _title_text(self):
        return [SCREEN_TITLES[self.screen]]

    def _list_text(self):
        """城堡建筑列表，OCR 逐项成框。"""
        items = ["城堡管理", "市场", "铁匠铺", "炼金工坊", "训练所"]
        if self.scrolled and self.hall_reachable:
            items.append("城堡主厅")
        return items

    def _text_for(self, node):
        roi = PIPELINE[node].get("roi")
        return self._title_text() if roi == TITLE_ROI else self._list_text()

    def run_recognition(self, node, img=None, pipeline_override=None):
        if node not in PIPELINE:
            return SimpleNamespace(hit=False, all_results=[])
        hit = _matches(node, self._text_for(node))
        return SimpleNamespace(hit=hit, all_results=[])

    def run_task(self, node, pipeline_override=None):
        self.tasks.append(node)
        succeeded = False
        if node == "CastleEntry":
            # 只有大地图上才有底栏「城堡」页签
            succeeded = self.screen == "map"
            if succeeded:
                self.screen = "list"
        elif node == "CastleHallEntry":
            succeeded = _matches(node, self._text_for(node))
            if succeeded:
                self.screen = "hall"
        elif node == "CastleMarryEntry":
            succeeded = self.screen == "hall"
            if succeeded:
                self.screen = "marry"
        elif node == "CastleSwipeDown":
            succeeded = True
            self.scrolled = True
        return SimpleNamespace(status=SimpleNamespace(succeeded=succeeded))


class MarryNavigationTest(unittest.TestCase):
    def setUp(self):
        self.processor = marry.MarryProcessor()
        self.processor._reset_state()
        for patcher in (
            patch.object(marry, "screencap", lambda ctx: object()),
            # 识别统一走 utils.screen.recognize，截图入口也在 utils.screen 里
            patch("utils.screen.screencap", lambda ctx: _IMG),
            # 缩短等待预算，避免失败路径把单测拖成分钟级
            patch.multiple(
                marry,
                CASTLE_NAV_TIMEOUT=2.0,
                CASTLE_SCREEN_WAIT=0.2,
                CASTLE_POLL_INTERVAL=0.01,
            ),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_enters_marry_window_from_map(self):
        """大地图 → 城堡列表 → 城堡主厅 → 联姻界面，全程有界走通。"""
        context = FakeMarryContext(screen="map")

        self.assertTrue(self.processor._enter_marry_window(context))
        self.assertEqual(context.screen, "marry")
        self.assertIn("CastleEntry", context.tasks)
        self.assertIn("CastleSwipeDown", context.tasks)
        self.assertIn("CastleHallEntry", context.tasks)
        self.assertIn("CastleMarryEntry", context.tasks)

    def test_already_in_marry_window_is_noop(self):
        """已经在联姻界面时不点任何东西（幂等路径）。"""
        context = FakeMarryContext(screen="marry")

        self.assertTrue(self.processor._enter_marry_window(context))
        self.assertEqual(context.tasks, [])

    def test_screen_states_are_mutually_exclusive(self):
        """三个页面确认节点必须互斥，否则状态机会走进错误的分支。"""
        expected = {
            "map": set(),
            "list": {"CastleListScreen"},
            "hall": {"CastleHallScreen"},
            "marry": {"CastleMarryWindow"},
        }
        nodes = ("CastleMarryWindow", "CastleHallScreen", "CastleListScreen")
        for screen, want in expected.items():
            context = FakeMarryContext(screen=screen)
            hit = {node for node in nodes if context.run_recognition(node).hit}
            self.assertEqual(hit, want, f"{screen} 页面命中了错误的节点集合")

    def test_no_scroll_on_hall_screen(self):
        """已经在城堡主厅时直接点「联姻」，不该去滚列表。"""
        context = FakeMarryContext(screen="hall")

        self.assertTrue(self.processor._enter_marry_window(context))
        self.assertNotIn("CastleSwipeDown", context.tasks)
        self.assertIn("CastleMarryEntry", context.tasks)

    def test_fails_fast_when_castle_unreachable(self):
        """进不去城堡时必须有界失败，不能像旧 CastleHall 跳转链那样无限滚动。"""
        context = FakeMarryContext(screen="map")
        original_run_task = context.run_task

        def run_task(node, pipeline_override=None):
            original_run_task(node, pipeline_override)
            if node == "CastleEntry":
                # 底栏「城堡」点不动，页面始终停在大地图
                context.screen = "map"

        context.run_task = run_task

        started = time.monotonic()
        self.assertFalse(self.processor._enter_marry_window(context))
        self.assertLess(time.monotonic() - started, 5.0, "失败路径必须快速返回")
        self.assertGreater(context.tasks.count("CastleEntry"), 0, "应该尝试过进城堡")

    def test_scroll_budget_is_bounded(self):
        """城堡列表里找不到「城堡主厅」时，下滑次数受全局预算约束。"""
        context = FakeMarryContext(screen="list", hall_reachable=False)

        self.assertFalse(self.processor._enter_marry_window(context))
        self.assertEqual(
            context.tasks.count("CastleSwipeDown"),
            marry.CASTLE_LIST_MAX_SCROLLS,
            "列表下滑次数必须正好用完预算且不超",
        )


if __name__ == "__main__":
    unittest.main()
