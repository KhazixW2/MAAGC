"""任务结果判定的统一入口。

原先只有 ``fight_utils._task_succeeded`` 一份实现，``zshg`` 侧需要同样语义时
无法直接复用——``fight`` 已经依赖 ``zshg``（``action.zshg.task_hud_recognizer``），
反向 import 会成环，因此收敛到 ``utils`` 这一层。
"""

from typing import Any


def task_succeeded(result: Any) -> bool:
    """任务是否执行成功。

    Args:
        result: ``Context.run_task()`` 返回的 TaskDetail（失败时可能为 None）

    Returns:
        成功返回 True，否则 False
    """
    status = getattr(result, "status", None)
    return bool(status is not None and getattr(status, "succeeded", False))
