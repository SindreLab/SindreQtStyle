"""Windows 原生标题栏互操作，不修改全局系统设置或替换原窗口过程。"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QPoint
from PySide6.QtWidgets import QWidget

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
        self.user = ctypes.WinDLL("user32", use_last_error=True)
        self.user.ScreenToClient.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
        self.user.ScreenToClient.restype = wintypes.BOOL
        self.user.GetSystemMenu.argtypes = [wintypes.HWND, wintypes.BOOL]
        self.user.GetSystemMenu.restype = wintypes.HMENU
        self.user.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
        self.user.GetCursorPos.restype = wintypes.BOOL
        self.user.TrackPopupMenuEx.argtypes = [
            wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.HWND, ctypes.c_void_p,
        ]
        self.user.TrackPopupMenuEx.restype = wintypes.UINT
        self.user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        self.user.PostMessageW.restype = wintypes.BOOL

    def show_menu(self, window: QWidget) -> bool:
        """打开 Windows 自己的系统菜单，保留系统语言及系统命令处理。"""
        if window.windowHandle() is None:
            return False
        hwnd = int(window.winId())
        menu = self.user.GetSystemMenu(hwnd, False)
        point = wintypes.POINT()
        if not menu or not self.user.GetCursorPos(ctypes.byref(point)):
            return False
        command = self.user.TrackPopupMenuEx(menu, 0x0100 | 0x0002, point.x, point.y, hwnd, None)
        if command:
            self.user.PostMessageW(hwnd, 0x0112, command, 0)  # WM_SYSCOMMAND
        return True

    def nativeEventFilter(self, event_type, message):
        if bytes(event_type) != b"windows_generic_MSG" or message is None or int(message) == 0:
            return False, 0
        msg = wintypes.MSG.from_address(int(message))
        if msg.message not in (WM_NCHITTEST, WM_NCLBUTTONDOWN, WM_NCLBUTTONUP, WM_NCMOUSELEAVE, WM_CANCELMODE):
            return False, 0
        window = QWidget.find(int(msg.hWnd)) if msg.hWnd else None
        bar = self.manager.get_window(window) if window is not None else None
        if bar is None or not bar.isVisible():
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
