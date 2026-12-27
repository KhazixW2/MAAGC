import json
import sys
import unittest
from itertools import product
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))

from action.zshg.daily_task import DailyTaskProcessor  # noqa: E402


class DailyTaskOptionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assets = ROOT / "assets"
        interface = json.loads((assets / "interface.json").read_text(encoding="utf-8"))
        options = interface["option"]["DailyTaskSubTaskSwitch"]
        cls.cases = {case["name"]: case["pipeline_override"] for case in options["cases"]}
        path = assets / "resource/base/pipeline/main_ui.json"
        cls.nodes = json.loads(path.read_text(encoding="utf-8"))

    def test_daily_task_only_runs_selected_entries(self):
        entries = {
            "购买市场折扣物品": "BigMapMarket",
            "商城免费礼包": "BigMapMall",
            "悬赏令领取": "BigMapRewardToken",
        }
        for flags in product((False, True), repeat=len(entries)):
            selected = [name for name, enabled in zip(entries, flags) if enabled]
            with self.subTest(selected=selected):
                # 未勾选的选项没有 override，MaaFramework 会沿用节点的默认值。
                enabled = {k: self.nodes[k].get("enabled", True) for k in entries.values()}
                for name in selected:
                    for entry, override in self.cases[name].items():
                        enabled[entry] = override["enabled"]
                called = []
                context = SimpleNamespace(
                    tasker=SimpleNamespace(stopping=False),
                    get_node_data=lambda entry: {"enabled": enabled[entry]},
                    run_task=called.append,
                )
                DailyTaskProcessor().run(context, None)
                self.assertEqual(
                    called,
                    [task for name in selected for task in (entries[name], "UI_ReturnBigMap")],
                )

    def test_reward_tokens_finish_after_second_button(self):
        # 第二个按钮再 JumpBack 会回到两个按钮都已达 max_hit 的节点。
        self.assertEqual(
            self.nodes["BigMapRewardTokenStart"]["next"],
            ["[JumpBack]BigMapRewardToken1", "BigMapRewardToken2"],
        )
        self.assertEqual(self.nodes["BigMapRewardToken1"]["max_hit"], 1)
