"""平台能力开关 —— POSIX / Windows 差异的集中判定。

被测代码本身不该依赖这些差异（该适配的都收敛在 ``runtime/win_compat.py``），
但**测试用软链造样本**、**断言文件权限位**、**用上游真机样本做黄金值**这几类用例
没法跨平台成立：Windows 普通用户建不了符号链接（``WinError 1314``）、``chmod``
不落权限位、真机样本是 macOS 路径。与其让它们在 Windows 上红一片（红的意思是
「功能坏了」，而实际是「这个判据在这里没有对应物」），不如显式跳过并在报告里
说清为什么。

用法：

    from tests.platform_marks import posix_only, requires_symlink

    @requires_symlink
    def test_symlink_top_level_skipped(tmp_path): ...

    @posix_only
    def test_file_is_written_with_0600_permissions(tmp_path): ...
"""

import os
import tempfile

import pytest


def _can_create_symlinks() -> bool:
    """当前用户能不能建符号链接。

    POSIX 恒为真。Windows 上普通用户没有 ``SeCreateSymbolicLinkPrivilege``，
    ``os.symlink`` 直接抛 ``WinError 1314``「客户端没有所需的特权」——只有开了
    开发者模式或用管理员运行才行。产物代码已经不依赖这个权限（skills 目录改走
    junction，见 ``runtime/win_compat.link_dir``），但测试里手搓软链当样本的用例
    绕不开，只能跳过。
    """
    if os.name != "nt":
        return True
    with tempfile.TemporaryDirectory() as tmp:
        target = os.path.join(tmp, "target.txt")
        link = os.path.join(tmp, "link.txt")
        with open(target, "w", encoding="utf-8"):
            pass
        try:
            os.symlink(target, link)
            return True
        except OSError:
            return False


CAN_CREATE_SYMLINKS = _can_create_symlinks()

requires_symlink = pytest.mark.skipif(
    not CAN_CREATE_SYMLINKS,
    reason=(
        "当前账户无权创建符号链接（Windows 需开发者模式或以管理员运行）；"
        "该用例用软链造样本，验证的正是链接语义本身"
    ),
)

posix_only = pytest.mark.skipif(
    os.name == "nt",
    reason=(
        "该用例断言 POSIX / macOS 平台行为（文件权限位、根路径解析、上游真机样本、"
        "macOS 特有的 reveal 命令），Windows 无对应物或走另一条分支"
    ),
)
