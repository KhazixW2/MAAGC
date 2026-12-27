"""Run with the bundled Android interpreter from the unpacked PI directory."""
import android_main

import numpy as np
import cv2
from maa.toolkit import Toolkit
from maa.resource import Resource

Toolkit.init_option("./")
resource = Resource()
assert resource.post_bundle("resource/base").wait().succeeded
image = np.zeros((128, 128, 3), dtype=np.uint8)
image[30:60, 30:60, 0] = 255
hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
mask = cv2.inRange(hsv, (95, 80, 130), (125, 255, 255))
assert cv2.countNonZero(mask) == 900
assert cv2.connectedComponentsWithStats(mask)[2][1].tolist() == [30, 30, 30, 30, 900]
gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
assert cv2.resize(gray, (40, 60)).shape == (60, 40)
edges = cv2.Sobel(gray, cv2.CV_32F, 1, 1)
shift, score = cv2.phaseCorrelate(edges, np.roll(edges, 4, axis=1))
assert abs(shift[0] - 4) < 0.1 and score > 0.5, (shift, score)
ok, png = cv2.imencode(".png", image)
assert ok and not cv2.absdiff(image, cv2._run("decode", png.reshape(-1, 1))[0]).any()
print("MAAGC Android smoke test passed")
