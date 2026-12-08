"""统一的截图读取。

原先 fight_utils / pirate_raid_processor / auto_fight_processor 各有一份
逐字相同的 ``_screencap``，截图失败语义靠约定维持一致。这里收敛成一份实现：
截图失败一律返回 None，由调用方决定如何处理，不抛异常。

注意：MaaFramework 的 ``run_recognition`` 只接受 uint8 的 numpy 数组，
传 None 或空字节都会在绑定层抛 TypeError；而异常发生在 ctypes 回调里
会被静默吞掉（"Exception ignored on calling ctypes callback function"），
调用方只能看到一个没有原因的失败。因此这里必须自己守住类型：
控制器在切图/断连瞬间可能返回空字节，直接透传会让上层炸掉。
"""

from types import SimpleNamespace
from typing import Any, Optional

import numpy

from maa.context import Context

# 截图失败时重试的次数（控制器偶发返回空字节）
SCREENSHOT_RETRY = 2


def screencap(context: Context) -> Optional[Any]:
    """截取当前画面；失败返回 None。"""
    for _ in range(SCREENSHOT_RETRY):
        job = context.tasker.controller.post_screencap().wait()
        if not job.succeeded:
            continue
        image = job.get()
        if isinstance(image, numpy.ndarray) and image.dtype == numpy.uint8:
            return image
        # 空字节/其它类型：控制器没给出可用画面，重试一次
    return None


def recognize(context: Context, node: str, img: Optional[Any] = None) -> Any:
    """识别一个节点；截图不可用时返回「未命中」，而不是抛异常。

    ``Context.run_recognition`` 只接受 uint8 的 numpy 数组，传 None 或空字节
    会在绑定层抛 TypeError；而异常发生在 ctypes 回调里会被静默吞掉
    （"Exception ignored on calling ctypes callback function"），
    调用方只看到一个没有原因的失败。这里统一挡一层。
    """
    if img is None:
        img = screencap(context)
    if img is None:
        return SimpleNamespace(hit=False, all_results=[], best_result=None)
    reco = context.run_recognition(node, img)
    if reco is None:
        return SimpleNamespace(hit=False, all_results=[], best_result=None)
    return reco
