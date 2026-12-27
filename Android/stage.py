"""Prepare an Android PI tree without modifying desktop resources."""
import json
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ASSETS = ROOT / "assets"


def stage():
    out = HERE / "stage"
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ROOT / "agent", out / "agent",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "debug", "test_*.py"))
    for name in ("android_main.py", "cv2.py"):
        shutil.copy2(HERE / name, out / "agent")
    for name in ("resource", "table"):
        shutil.copytree(ASSETS / name, out / name, ignore=shutil.ignore_patterns(".gitignore"))
    shutil.copytree(ASSETS / "MaaCommonAssets/OCR/ppocr_v4/zh_cn",
                    out / "resource/base/model/ocr", dirs_exist_ok=True)
    # Unattended runs must not fall back to spending crystals on rerolls.
    city = out / "resource/base/pipeline/city.json"
    city_nodes = json.loads(city.read_text(encoding="utf-8"))
    city_nodes["FindCityTask_Refresh"]["enabled"] = False
    city.write_text(json.dumps(city_nodes, ensure_ascii=False, indent=4), encoding="utf-8")
    # On MuMu 12 the launcher moves the task back to display 0 and starts
    # AppActivity twice. Launch the game's exported activity on the target display.
    startup = out / "resource/base/pipeline/start_up.json"
    nodes = json.loads(startup.read_text(encoding="utf-8"))
    if nodes["AppStartUp"]["package"] == "com.lms.knight":
        nodes["AppStartUp"]["package"] = "com.lms.knight/org.cocos2dx.lua.AppActivity"
        # Leave time for the login spinner to clear before looking for the
        # button again. A stale second tap can open a fortress on the map.
        nodes["GameEnterGame"]["post_delay"] = max(nodes["GameEnterGame"]["post_delay"], 8000)
        startup.write_text(json.dumps(nodes, ensure_ascii=False, indent=4), encoding="utf-8")
    shutil.copy2(ROOT / "LICENSE", out)
    data = json.loads((ASSETS / "interface.json").read_text(encoding="utf-8"))
    data["agent"] = {"child_exec": "python3", "child_args": ["-u", "agent/android_main.py"]}
    data.pop("mirrorchyan_rid", None)
    data.pop("mirrorchyan_multiplatform", None)
    (out / "interface.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    stage()
