"""runtime/terminal_ws.py — 会话底部终端（PTY <-> WebSocket 桥）。

从 ``session_server`` 拆出：这是纯传输层的进程/文件描述符管理，与会话图、节点、
鉴权都无关。路由只负责把「会话项目目录」解析出来交给 :func:`serve_terminal`。

上行消息 = 键盘原始文本；``{"type":"resize",cols,rows}`` 同步窗口尺寸。
下行消息 = PTY 输出。WebSocket 断开时杀掉整个进程组（bash 派生的子命令一起走）。

平台差异：POSIX 走 ``pty.fork`` + ``fcntl.ioctl`` 调整尺寸；Windows 没有
``pty`` / ``fcntl`` / ``termios``，改走 ConPTY（``pywinpty``）跑 PowerShell，
语义对齐：同样的上行/下行消息格式、同样的 resize 处理、断开即杀进程。
可用 ``AICU_TERM_SHELL`` 指定 Windows 下的 shell（默认 ``powershell.exe``）。
"""
from __future__ import annotations

import asyncio
import json
import os

from fastapi import WebSocket, WebSocketDisconnect

_IS_WINDOWS = os.name == "nt"

if _IS_WINDOWS:  # pragma: no cover - 平台分支
    _WinPtyProcess = None
    try:
        from winpty import PtyProcess as _WinPtyProcess  # type: ignore
    except ImportError:  # pywinpty 未安装：终端面板降级为一条提示
        _WinPtyProcess = None
else:  # pragma: no cover - 平台分支
    import fcntl
    import pty
    import signal
    import struct
    import termios

    _WinPtyProcess = None


async def serve_terminal(ws: WebSocket, cwd: str) -> None:
    """在 ``cwd`` 启动交互式 shell（PTY），把双向数据接到 ``ws`` 上，断开即清理。"""
    if _IS_WINDOWS:
        await _serve_terminal_windows(ws, cwd)
        return

    os.makedirs(cwd, exist_ok=True)

    await ws.accept()

    pid, fd = pty.fork()
    if pid == 0:  # 子进程：切到共享工作区后 exec bash
        try:
            os.chdir(cwd)
            os.environ.setdefault("TERM", "xterm-256color")
        except OSError:
            os._exit(127)
        try:
            os.execvp("bash", ["bash", "-l"])
        except OSError:
            os._exit(127)

    loop = asyncio.get_running_loop()
    closed = False

    def cleanup() -> None:
        nonlocal closed
        if closed:
            return
        closed = True
        # pty.fork 的子进程是会话首进程，pgid == pid；杀整组覆盖 bash 派生的子命令。
        for sig in (signal.SIGHUP, signal.SIGKILL):
            try:
                os.killpg(pid, sig)
            except (ProcessLookupError, PermissionError):
                pass
        try:
            os.waitpid(pid, 0)
        except ChildProcessError:
            pass
        try:
            os.close(fd)
        except OSError:
            pass

    async def pty_to_ws() -> None:
        try:
            while True:
                try:
                    data = await loop.run_in_executor(None, os.read, fd, 65536)
                except OSError:  # 子进程退出 → 读 master 返回 EIO
                    break
                if not data:
                    break
                await ws.send_text(data.decode("utf-8", errors="replace"))
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            cleanup()

    reader = asyncio.create_task(pty_to_ws())

    try:
        while True:
            message = await ws.receive_text()
            if message.startswith('{"type":"resize"'):
                try:
                    payload = json.loads(message)
                    cols = int(payload.get("cols", 0))
                    rows = int(payload.get("rows", 0))
                    if cols > 0 and rows > 0:
                        fcntl.ioctl(
                            fd,
                            termios.TIOCSWINSZ,
                            struct.pack("HHHH", rows, cols, 0, 0),
                        )
                        os.kill(pid, signal.SIGWINCH)
                except (ValueError, OSError):
                    pass
                continue
            try:
                await loop.run_in_executor(
                    None, os.write, fd, message.encode("utf-8")
                )
            except OSError:
                break
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        cleanup()
        if not reader.done():
            reader.cancel()


# --------------------------------------------------------------------------- #
# Windows：ConPTY via pywinpty
# --------------------------------------------------------------------------- #

def _windows_shell_argv() -> list[str]:
    shell = os.environ.get("AICU_TERM_SHELL") or "powershell.exe"
    argv = [shell]
    low = shell.lower()
    if low.endswith(("powershell.exe", "pwsh.exe")):
        argv += ["-NoLogo", "-NoProfile"]
    return argv


async def _serve_terminal_windows(ws: WebSocket, cwd: str) -> None:
    cwd = os.path.abspath(cwd or os.getcwd())
    os.makedirs(cwd, exist_ok=True)

    await ws.accept()

    if _WinPtyProcess is None:
        await ws.send_text(
            "\r\n[terminal] Windows 终端需要 pywinpty，当前未安装。"
            "请先执行: .venv/Scripts/pip install pywinpty\r\n"
        )
        await ws.close()
        return

    try:
        proc = _WinPtyProcess.spawn(
            _windows_shell_argv(), dimensions=(24, 80), cwd=cwd
        )
    except Exception as exc:  # noqa: BLE001  启动失败要给前端一条可读信息
        await ws.send_text(f"\r\n[terminal] 启动 shell 失败: {exc}\r\n")
        await ws.close()
        return

    loop = asyncio.get_running_loop()
    closed = False

    def cleanup() -> None:
        nonlocal closed
        if closed:
            return
        closed = True
        try:
            proc.terminate(force=True)
        except Exception:  # noqa: BLE001  进程可能已退出
            pass
        try:
            proc.close()
        except Exception:  # noqa: BLE001
            pass

    def _read() -> str:
        """阻塞读一块 ConPTY 输出；进程结束返回空串。"""
        try:
            return proc.read(65536)
        except (EOFError, OSError, ValueError):
            return ""
        except Exception:  # noqa: BLE001  pywinpty 在进程已退出时抛的异常不统一
            return ""

    async def pty_to_ws() -> None:
        try:
            while not closed:
                data = await loop.run_in_executor(None, _read)
                if not data:
                    break
                await ws.send_text(data)
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            cleanup()

    reader = asyncio.create_task(pty_to_ws())

    try:
        while True:
            message = await ws.receive_text()
            if message.startswith('{"type":"resize"'):
                try:
                    payload = json.loads(message)
                    cols = int(payload.get("cols", 0))
                    rows = int(payload.get("rows", 0))
                    if cols > 0 and rows > 0:
                        proc.setwinsize(rows, cols)
                except Exception:  # noqa: BLE001  尺寸不合法/进程已退出都不该断开连接
                    pass
                continue
            try:
                proc.write(message)
            except Exception:  # noqa: BLE001
                break
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        cleanup()
        if not reader.done():
            reader.cancel()
