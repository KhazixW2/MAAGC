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

import time
from types import SimpleNamespace
from typing import Any, Callable, Optional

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


def _miss() -> Any:
    """构造一个「未命中」的识别结果。

    字段与 MaaFramework 的 ``RecognitionDetail`` 对齐，调用方可以像对待
    真实结果一样读 ``.hit`` / ``.all_results`` / ``.filtered_results`` /
    ``.best_result`` / ``.box``，不需要在每个调用点重新判空。
    """
    return SimpleNamespace(
        hit=False,
        all_results=[],
        filtered_results=[],
        best_result=None,
        box=None,
        nodes=[],
    )


def recognize(
    context: Context,
    node: str,
    img: Optional[Any] = None,
    pipeline_override: Optional[dict] = None,
) -> Any:
    """识别一个节点；截图不可用时返回「未命中」，而不是抛异常。

    ``Context.run_recognition`` 只接受 uint8 的 numpy 数组，传 None 或空字节
    会在绑定层抛 TypeError；而异常发生在 ctypes 回调里会被静默吞掉
    （"Exception ignored on calling ctypes callback function"），
    调用方只看到一个没有原因的失败。这里统一挡一层。

    Args:
        context: MAA 上下文对象
        node: pipeline 节点名
        img: 已截好的画面；为 None 时现截一张
        pipeline_override: 临时覆盖节点的识别参数（ROI/expected 等）

    Returns:
        识别结果；截图不可用时返回「未命中」的占位结果
    """
    if img is None:
        img = screencap(context)
    if img is None:
        return _miss()
    reco = context.run_recognition(node, img, pipeline_override)
    if reco is None:
        return _miss()
    return reco


def wait_until(
    context: Context,
    predicate: Callable[[Any], bool],
    timeout: float,
    interval: float = 0.2,
) -> bool:
    """有界轮询等待某个画面条件成立。

    页面切换有加载时间（点底栏「城堡」后约 5 秒才渲染出城堡页），
    单帧识别会把「还在加载」误判成「不在该页面」，因此这里轮询等待。

    Args:
        context: MAA 上下文对象
        predicate: 收到一帧画面，判断条件是否成立的回调
        timeout: 总时间预算（秒）
        interval: 轮询间隔（秒）

    Returns:
        条件在预算内成立返回 True，超时返回 False
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if context.tasker.stopping:
            return False
        img = screencap(context)
        if img is not None and predicate(img):
            return True
        time.sleep(interval)
    return False
