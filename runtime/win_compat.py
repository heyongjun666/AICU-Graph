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
from pathlib import Path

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


def link_dir(src, dst) -> None:
    """把 ``src`` 目录接到 ``dst``，三者按优先级退让。

    1. **符号链接**——POSIX 与开了开发者模式/有特权的 Windows 都走这条，
       零拷贝、源目录一改就同步。
    2. **目录 junction**（``mklink /J``）——Windows 上普通用户没有
       ``SeCreateSymbolicLinkPrivilege``，``os.symlink`` 会直接抛 ``WinError 1314``
       「客户端没有所需的特权」。junction 效果等价（同样指向源目录、不复制内容），
       但不需要任何特权，是 Windows 上的正规退路。
    3. **拷贝一份**——前两条都被拒时兜底。多占点空间，总好过 Worker 起不来。

    ``dst`` 必须不存在（调用方负责先清空目标父目录）。
    """
    src = Path(src)
    dst = Path(dst)
    try:
        dst.symlink_to(src, target_is_directory=True)
        return
    except (OSError, NotImplementedError):
        if not IS_WINDOWS:
            raise

    try:
        completed = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(dst.resolve()), str(src.resolve())],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
        )
        if completed.returncode == 0:
            return
    except (OSError, subprocess.SubprocessError):
        pass

    try:
        shutil.copytree(src, dst, dirs_exist_ok=True)
    except OSError as error:
        # 三条路全断是很罕见但会发生的（FAT32/网络盘不支持 junction、目标被占用等）。
        # 裸 WinError 对用户毫无意义，这里换成"能照着做"的话。
        raise OSError(
            f"无法把 {src} 接入 {dst}：符号链接与目录 junction 均失败，"
            f"拷贝兜底也失败（{error}）。可尝试：① 开启 Windows 开发者模式"
            f"（设置 → 系统 → 开发者选项）；② 以管理员身份运行；"
            f"③ 若目标位于 FAT32 或网络盘，junction 不可用，请改用本地 NTFS 目录。"
        ) from error


def is_dir_link(path) -> bool:
    """``path`` 是否指向别处的目录链接 —— 符号链接或 Windows junction。

    Windows 上 junction 的 ``is_symlink()`` 恒为 False（它属于另一类 reparse
    point），只判 ``is_symlink`` 会把退路误判成「没接上」。
    """
    candidate = Path(path)
    return candidate.is_symlink() or bool(
        getattr(candidate, "is_junction", lambda: False)()
    )


def unlink_dir_link(path) -> None:
    """摘掉目录链接**本身**，绝不触碰它指向的内容。"""
    target = Path(path)
    try:
        os.rmdir(target)  # junction / Windows 目录符号链接都走这条
    except OSError:
        os.unlink(target)  # POSIX 上的目录软链


def rmtree(path) -> None:
    """删除目录树，但**先把里面的目录链接摘掉**再交给 ``shutil.rmtree``。

    这是个安全垫，不是功能：``link_dir`` 在 Windows 上可能落下 junction，而
    junction 在 Python 眼里就是个普通目录。Python 3.13 的 ``shutil.rmtree`` 已经
    不会递归进去，但项目声明支持 3.10+，老版本没有这层保护 —— 一旦递归，被删的是
    junction 指向的**源目录**（也就是仓库里的 ``skills/``），内容连同一起没。
    先摘链接，源目录就永远安全。
    """
    target = Path(path)
    if is_dir_link(target):
        unlink_dir_link(target)
        return
    if target.is_dir():
        for child in list(target.iterdir()):
            if is_dir_link(child):
                unlink_dir_link(child)
    shutil.rmtree(target)
