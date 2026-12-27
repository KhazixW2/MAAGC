"""Build the Python agent's OpenCV adapter against MaaFramework's Android binaries."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
URL = "https://repo.maven.apache.org/maven2/org/opencv/opencv/4.12.0/opencv-4.12.0.aar"
SHA256 = "f71846a313388d9da667a59be1e921669fcf792d1ba264b3898253ca789bc3f0"
INCLUDE = "prefab/modules/opencv_java4/include/"
TARGETS = {"arm64-v8a": "aarch64", "x86_64": "x86_64"}


def build():
    ndk = Path(os.environ["ANDROID_NDK_HOME"])
    host = {"win32": "windows", "linux": "linux", "darwin": "darwin"}[sys.platform]
    compiler = ndk / "toolchains/llvm/prebuilt" / f"{host}-x86_64/bin/clang++"
    CACHE.mkdir(exist_ok=True)
    aar = CACHE / "cv.aar"
    if not aar.exists():
        urllib.request.urlretrieve(URL, aar)
    if hashlib.sha256(aar.read_bytes()).hexdigest() != SHA256:
        raise ValueError(f"Check download integrity: {aar}")
    with zipfile.ZipFile(aar) as archive:
        for entry in archive.namelist():
            if entry.startswith(INCLUDE):
                archive.extract(entry, CACHE)
    for abi, arch in TARGETS.items():
        libs = HERE / "MaaFwApp/app/src/main/jniLibs" / abi
        output = HERE / "agent-dist" / abi / "bundle/prefix/lib/libmaagc_vision.so"
        subprocess.run([
            str(compiler), f"--target={arch}-linux-android28", "-std=c++17",
            "-fPIC", "-shared", "-O2", "-s", "-Wl,-z,defs,-z,max-page-size=16384",
            "-I", CACHE / INCLUDE, HERE / "vision.cpp", "-L", libs,
            "-lopencv_world4", "-o", output,
        ], check=True)


if __name__ == "__main__":
    build()
