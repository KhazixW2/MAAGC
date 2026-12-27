"""Build the universal debug APK. See README.md for SDK prerequisites."""
import argparse
from pathlib import Path
import io
import zipfile
import os
import re
import shutil
import subprocess
import sys

from build_vision import HERE, build
from stage import stage

APP = HERE / "MaaFwApp"
PATCHES = [HERE / "portrait.patch", HERE / "native.patch", HERE / "pi-install.patch"]


def prepare():
    requirements = (HERE.parent / "requirements.txt").read_text(encoding="utf-8")
    version = re.search(r"(?m)^maafw==([0-9.]+)$", requirements)[1]
    loguru = re.search(r"(?m)^loguru==[0-9.]+$", requirements)[0]
    subprocess.run([
        sys.executable, APP / "scripts/setup_maa_framework.py",
        "--abi", "all", "--tag", f"v{version}",
    ], check=True)
    subprocess.run([
        sys.executable, APP / "scripts/build_agent_bundle.py",
        "--out", HERE / "agent-dist", "--work", HERE / "cache",
        "--abi", "arm64-v8a", "--abi", "x86_64",
        "--core-tag", f"3.13.15-maafw{version}", "--require", loguru, "--no-deps",
    ], check=True)
    build()


def assemble():
    stage()
    apply = ["git", "apply"]
    subprocess.run([*apply, "--check", *PATCHES], cwd=APP, check=True)
    subprocess.run([*apply, *PATCHES], cwd=APP, check=True)
    try:
        gradle = APP / ("gradlew.bat" if os.name == "nt" else "gradlew")
        env = dict(os.environ, PI_PROFILE=str(HERE / "profile.yaml"),
                   BUILD_NDK_VERSION=Path(os.environ["ANDROID_NDK_HOME"]).name)
        subprocess.run([gradle, ":app:assembleDebug"], cwd=APP, env=env, check=True)
    finally:
        subprocess.run([*apply, "-R", *PATCHES], cwd=APP, check=True)
    apk, = (APP / "app/build/outputs/apk/debug").glob("*.apk")
    with zipfile.ZipFile(apk) as package:
        with zipfile.ZipFile(io.BytesIO(package.read("assets/agent/bundle.zip"))) as runtimes:
            for abi in ("arm64-v8a", "x86_64"):
                for lib in ("libMaaFramework.so", "libMaaAgentServer.so"):
                    package.getinfo(f"lib/{abi}/{lib}")
                for lib in ("libfastdeploy_ppocr.so", "libopencv_world4.so"):
                    source = APP / "app/src/main/jniLibs" / abi / lib
                    if package.read(f"lib/{abi}/{lib}") != source.read_bytes():
                        raise RuntimeError(f"Gradle modified the prebuilt library {abi}/{lib}")
                for path in ("bin/python3", "prefix/lib/libmaagc_vision.so", "site-packages/pure.zip"):
                    runtimes.getinfo(f"{abi}/{path}")
        with zipfile.ZipFile(io.BytesIO(package.read("assets/pi.zip"))) as pi:
            for path in ("interface.json", "agent/android_main.py", "agent/cv2.py",
                         "resource/base/model/ocr/rec.onnx", "table/task_blacklist.json"):
                pi.getinfo(path)
    shutil.copy2(apk, HERE / "MAAGC-android-universal-debug.apk")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reuse-runtime", action="store_true", help="Reuse native libraries and Python bundles")
    if not parser.parse_args().reuse_runtime:
        prepare()
    assemble()
