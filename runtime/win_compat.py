"""runtime/win_compat.py — 跨平台进程树终止。

上游只在 POSIX 上跑，超时/暂停时一律 ``os.killpg(os.getpgid(pid), SIGKILL)``。
Windows 既没有 ``os.killpg`` / ``os.getpgid``，也没有 ``signal.SIGKILL``，
因此把这套语义收敛到这里：POSIX 仍然杀整个进程组，Windows 用
``taskkill /T /F`` 杀整棵进程树（等价效果：CLI 派生的子进程一起走）。
"""
from __future__ import annotations

import os
import shutil
import signal
import subprocess

IS_WINDOWS = os.name == "nt"

# Windows 下 signal 模块没有 SIGKILL；取 SIGTERM 作为等价常量，
# 供需要传信号值的调用点使用（真正的终止走 taskkill）。
KILL_SIGNAL = getattr(signal, "SIGKILL", getattr(signal, "SIGTERM", 15))


def kill_process_tree(pid: int) -> None:
    """尽力终止 ``pid`` 及其全部后代。失败一律吞掉——调用点都在异常/清理路径上。"""
    if pid is None:
        return

    if IS_WINDOWS:
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=15,
            )
        except (OSError, subprocess.SubprocessError):
            pass
        return

    try:
        os.killpg(os.getpgid(pid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        pass


def resolve_executable(command: str) -> str:
    """把裸命令名解析成可被 CreateProcess 直接执行的路径。

    Windows 的 ``CreateProcess`` 不认 PATHEXT：``Popen(["codebuddy", ...])`` 直接
    ``FileNotFoundError``，而 npm 装的 CLI 实际落地是 ``codebuddy.CMD``。
    这里用 ``shutil.which`` 换成绝对路径（含扩展名）后再交给 Popen。
    POSIX 原样返回——那边 PATH 查找由 execvp 负责。
    """
    if not IS_WINDOWS or not command:
        return command
    if os.path.isabs(command) or os.sep in command or "/" in command:
        return command
    return shutil.which(command) or command


def resolve_argv(argv: list) -> list:
    """``resolve_executable`` 的列表版：只改写 argv[0]。"""
    if not argv:
        return argv
    head = resolve_executable(argv[0])
    if head == argv[0]:
        return argv
    return [head, *argv[1:]]
