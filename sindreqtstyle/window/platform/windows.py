"""Windows 原生标题栏互操作，不修改全局系统设置或替换原窗口过程。"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QPoint
from PySide6.QtWidgets import QWidget
from shiboken6 import isValid

from .material import current_handle, is_own_top_level

WM_NCHITTEST = 0x0084
WM_NCLBUTTONDOWN = 0x00A1
WM_NCLBUTTONUP = 0x00A2
WM_NCMOUSELEAVE = 0x02A2
WM_CANCELMODE = 0x001F
HTMAXBUTTON = 9


def signed_point(lparam: int):
    """取出有符号屏幕坐标；副显示器可能位于主屏左侧或上方。"""
    return (ctypes.c_int16(lparam & 0xffff).value, ctypes.c_int16((lparam >> 16) & 0xffff).value)


class WindowsCaption(QAbstractNativeEventFilter):
    """向 Windows 11 声明最大化按钮命中区；非相关窗口消息留给 Qt。"""

    def __init__(self, manager):
        super().__init__()
        self.manager = manager
        self.last_key = None
        self.user = ctypes.WinDLL("user32", use_last_error=True)
        self.user.ScreenToClient.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
        self.user.ScreenToClient.restype = wintypes.BOOL
        self.user.GetSystemMenu.argtypes = [wintypes.HWND, wintypes.BOOL]
        self.user.GetSystemMenu.restype = wintypes.HMENU
        self.user.IsMenu.argtypes = [wintypes.HMENU]
        self.user.IsMenu.restype = wintypes.BOOL
        self.user.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
        self.user.GetCursorPos.restype = wintypes.BOOL
        self.user.TrackPopupMenuEx.argtypes = [
            wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.HWND, ctypes.c_void_p,
        ]
        self.user.TrackPopupMenuEx.restype = wintypes.UINT
        self.user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        self.user.PostMessageW.restype = wintypes.BOOL

    def managed_caption(self, window):
        """核对本库仍管理的、已显示且实际 expose 的顶层宿主；不创建 HWND。"""
        if window is None or not isValid(window) or not window.isWindow() or not window.isVisible():
            return 0, None
        record = self.manager.records.get(id(window))
        if record is None or record.window is not window:
            return 0, None
        surface = window.windowHandle()
        if (surface is None or not isValid(surface) or not surface.isTopLevel()
                or not surface.isVisible() or not surface.isExposed()):
            return 0, None
        bar = self.manager.get_window(window)
        if bar is None or not isValid(bar) or not bar.isVisible() or bar.parentWidget() is not window:
            return 0, None
        return current_handle(window), bar

    def find_managed_caption(self, hwnd):
        """从正常 QWidget 映射或有限接管记录找到当前 HWND 对应标题栏。

        某些受管 QMainWindow 的 QWidget 内部 ID 为零，不能仅依赖 QWidget.find。
        上次命中的记录仅存整数 key，每次都重新核对实际句柄与当前接管状态。
        """
        if not is_own_top_level(hwnd):
            return None, None
        window = QWidget.find(hwnd)
        actual, bar = self.managed_caption(window)
        if actual == hwnd and bar is not None:
            self.last_key = id(window)
            return window, bar
        cached = self.manager.records.get(self.last_key)
        if cached is not None:
            actual, bar = self.managed_caption(cached.window)
            if actual == hwnd and bar is not None:
                return cached.window, bar
        for key, record in tuple(self.manager.records.items()):
            if key == self.last_key:
                continue
            actual, bar = self.managed_caption(record.window)
            if actual == hwnd and bar is not None:
                self.last_key = key
                return record.window, bar
        self.last_key = None
        return None, None

    def get_system_menu(self, window):
        """取得当前受管 HWND 的系统菜单句柄；无法支持时由 Qt 菜单降级。"""
        hwnd, bar = self.managed_caption(window)
        if not hwnd or bar is None:
            return 0, 0
        menu = self.user.GetSystemMenu(hwnd, False)
        if not menu or not self.user.IsMenu(menu):
            return 0, 0
        return hwnd, int(menu)

    def show_menu(self, window: QWidget) -> bool:
        """打开 Windows 自己的系统菜单，保留系统语言及系统命令处理。"""
        hwnd, menu = self.get_system_menu(window)
        point = wintypes.POINT()
        if not hwnd or not menu or not self.user.GetCursorPos(ctypes.byref(point)):
            return False
        command = self.user.TrackPopupMenuEx(menu, 0x0100 | 0x0002, point.x, point.y, hwnd, None)
        # 菜单可能进入系统消息循环，期间窗口可关闭或恢复；不可向失效的旧 HWND 发命令。
        if command and self.managed_caption(window)[0] == hwnd:
            self.user.PostMessageW(hwnd, 0x0112, command, 0)  # WM_SYSCOMMAND
        return True

    def nativeEventFilter(self, event_type, message):
        if bytes(event_type) != b"windows_generic_MSG" or message is None or int(message) == 0:
            return False, 0
        msg = wintypes.MSG.from_address(int(message))
        if msg.message not in (WM_NCHITTEST, WM_NCLBUTTONDOWN, WM_NCLBUTTONUP, WM_NCMOUSELEAVE, WM_CANCELMODE):
            return False, 0
        window, bar = self.find_managed_caption(int(msg.hWnd or 0))
        if window is None or bar is None:
            return False, 0
        button = bar.controls["maximize"]
        if not button.isVisible() or not button.isEnabled():
            return False, 0
        if msg.message == WM_NCHITTEST:
            pt = wintypes.POINT(*signed_point(msg.lParam))
            if not self.user.ScreenToClient(msg.hWnd, ctypes.byref(pt)):
                return False, 0
            scale = window.devicePixelRatioF()
            logical = QPoint(int(pt.x // scale), int(pt.y // scale))
            if button.rect().contains(button.mapFrom(window, logical)):
                return True, HTMAXBUTTON
        elif msg.message == WM_NCLBUTTONDOWN and msg.wParam == HTMAXBUTTON:
            button.setDown(True)
            return True, 0
        elif msg.message == WM_NCLBUTTONUP and msg.wParam == HTMAXBUTTON and button.isDown():
            button.setDown(False)
            bar.toggle_maximized()
            return True, 0
        elif msg.message in (WM_NCMOUSELEAVE, WM_CANCELMODE):
            button.setDown(False)
        return False, 0


def create_adapter(manager):
    """仅在真实 Windows Qt 平台且原生 API 可用时安装额外扩展。"""
    if sys.platform != "win32" or manager.app.platformName() != "windows":
        return None
    try:
        return WindowsCaption(manager)
    except (AttributeError, OSError):
        return None
