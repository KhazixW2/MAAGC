"""Android-only subset of cv2 used by MAAGC, backed by libopencv_world4."""
import ctypes as ct
from pathlib import Path

import numpy as np

COLOR_BGR2RGB, COLOR_BGR2GRAY, COLOR_BGR2HSV, CV_32F = 4, 6, 40, 5
_TYPES = {0: np.uint8, 4: np.int32, 5: np.float32, 6: np.float64}
_OUTPUT = ct.CFUNCTYPE(None, ct.c_void_p, *([ct.c_int] * 4))
_eval = ct.CDLL("libmaagc_vision.so").evaluate
_eval.restype = ct.c_char_p
_eval.argtypes = [ct.c_char_p, ct.c_void_p, ct.c_int, ct.c_int, ct.c_int,
                  ct.c_void_p, ct.c_int, ct.c_int, _OUTPUT]


def _run(op, image, x=0, y=0, other=None):
    dtype = np.float32 if op == "phase" else np.uint8
    image = np.ascontiguousarray(image, dtype=dtype)
    if image.ndim not in (2, 3) or not image.size:
        raise ValueError("Expected a nonempty image")
    channels = image.shape[2] if image.ndim == 3 else 1
    if other is not None:
        other = np.ascontiguousarray(other, dtype=dtype)
        if image.ndim != 2 or image.shape != other.shape:
            raise ValueError("phaseCorrelate requires two equal-sized grayscale images")
    results = []

    @_OUTPUT
    def copy(ptr, h, w, c, depth):
        dtype = np.dtype(_TYPES[depth])
        buf = ct.string_at(ptr, h * w * c * dtype.itemsize)
        results.append(np.frombuffer(buf, dtype).reshape((h, w, c) if c > 1 else (h, w)))

    error = _eval(op.encode(), image.ctypes.data, *image.shape[:2], channels,
                  other.ctypes.data if other is not None else None, x, y, copy)
    if error:
        raise ValueError(error.decode(errors="replace"))
    return results


def cvtColor(image, code):
    return _run("color", image, code)[0]


def resize(image, size):
    return _run("resize", image, *size)[0]


def Sobel(image, depth, dx, dy):
    if depth != CV_32F:
        raise ValueError("Only CV_32F is supported")
    return _run("sobel", image, dx, dy)[0]


def phaseCorrelate(first, second):
    x, y, score = _run("phase", first, other=second)[0][0]
    return (float(x), float(y)), float(score)


def connectedComponentsWithStats(mask):
    labels, stats, centers = _run("components", mask)
    return len(stats), labels, stats, centers


def inRange(image, low, high):
    return np.all((image >= low) & (image <= high), axis=2).astype(np.uint8) * 255


def absdiff(first, second):
    return np.maximum(first, second) - np.minimum(first, second)


countNonZero = np.count_nonzero


def imencode(ext, image):
    if ext != ".png":
        raise ValueError("Only PNG is supported")
    return True, _run("encode", image)[0].ravel()


def imread(path):
    if not Path(path).is_file():
        return None
    return _run("decode", np.fromfile(path, dtype=np.uint8).reshape(-1, 1))[0]
