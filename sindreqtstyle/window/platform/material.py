"""可逆的 Windows DWM 窗口效果。绝不把局部 QSS 渐变当成系统材质。"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from copy import deepcopy
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QWidget
from shiboken6 import isValid

from ..frameless import has_native_surface


DWMWA_NCRENDERING_ENABLED = 1
DWMWA_SYSTEMBACKDROP_TYPE = 38
SYSTEM_BACKDROPS = {"mica": 2, "acrylic": 3}
MIN_BACKDROP_BUILD = 22621


class FrameMargins(ctypes.Structure):
    """DwmExtendFrameIntoClientArea 需要的四个有符号物理像素值。"""

    _fields_ = [
        ("cxLeftWidth", ctypes.c_int),
        ("cxRightWidth", ctypes.c_int),
        ("cyTopHeight", ctypes.c_int),
        ("cyBottomHeight", ctypes.c_int),
    ]


class DwmApi:
    """只绑定公开 Win32 API；不改窗口过程、样式标志或全局系统设置。"""

    def __init__(self):
        self.dll = ctypes.WinDLL("dwmapi", use_last_error=True)
        self.build = sys.getwindowsversion().build
        self.dll.DwmIsCompositionEnabled.argtypes = [ctypes.POINTER(wintypes.BOOL)]
        self.dll.DwmIsCompositionEnabled.restype = ctypes.c_int32
        self.dll.DwmGetWindowAttribute.argtypes = [
            wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
        ]
        self.dll.DwmGetWindowAttribute.restype = ctypes.c_int32
        self.dll.DwmSetWindowAttribute.argtypes = [
            wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
        ]
        self.dll.DwmSetWindowAttribute.restype = ctypes.c_int32
        self.dll.DwmExtendFrameIntoClientArea.argtypes = [
            wintypes.HWND, ctypes.POINTER(FrameMargins),
        ]
        self.dll.DwmExtendFrameIntoClientArea.restype = ctypes.c_int32

    def composition(self):
        """获取当前合成状态及原始 HRESULT。"""
        enabled = wintypes.BOOL()
        hr = self.dll.DwmIsCompositionEnabled(ctypes.byref(enabled))
        return (hr, bool(enabled.value)) if hr >= 0 else (hr, False)

    def get(self, hwnd, attribute):
        """查询四字节整数 DWM 属性，失败时不能猜测旧值。"""
        value = ctypes.c_int32()
        hr = self.dll.DwmGetWindowAttribute(
            hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value),
        )
        return (hr, value.value if hr >= 0 else None)

    def set(self, hwnd, attribute, value):
        """修改指定的本应用窗口属性，保留原始 HRESULT。"""
        data = ctypes.c_int32(value)
        return self.dll.DwmSetWindowAttribute(
            hwnd, attribute, ctypes.byref(data), ctypes.sizeof(data),
        )

    def extend(self, hwnd, size):
        """仅用于明确所有权的帧：size=1 申请系统边框，size=0 还原。"""
        margin = FrameMargins(size, size, size, size)
        return self.dll.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margin))


def current_handle(window):
    """只读取已经存在的本窗口 HWND；绝不为了检测支持而调用 winId()。"""
    if (sys.platform != "win32" or QApplication.platformName() != "windows"
            or not isinstance(window, QWidget) or not isValid(window) or not window.isWindow()):
        return 0
    return int(window.internalWinId() or 0)


def eligible_window(window):
    """只允许普通自绘顶层；原生渲染、已有透明/无阴影需求均不做侵入式处理。"""
    types = (Qt.WindowType.Window, Qt.WindowType.Dialog)
    return (
        window.windowType() in types
        and bool(window.windowFlags() & Qt.WindowType.FramelessWindowHint)
        and not window.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        and not has_native_surface(window)
        and not window.isFullScreen()
    )


class WindowEffects:
    """随一个 Decoration 生存；不持有/修改其他窗口，不为状态查询创建 HWND。

    默认只保留宿主系统阴影。frame_owned=True 是调用方的所有权承诺：
    当前 HWND 的扩展 frame margins 为零且在本库使用期间没有其他写入者。
    无法证明时必须为 False；Win32 不提供原扩展 margin 的读取接口。
    """
    def __init__(self, window, *, api=None):
        self.window = window
        self.api = api  # 单元测试可注入；真实运行按需加载 dwmapi
        self.hwnd = 0
        self.frame_applied = False
        self.backdrop_original = None
        self.backdrop_applied = None
        self.request = None
        self.status = self.initial_status("none", "none")

    @staticmethod
    def initial_status(shadow, backdrop):
        return dict(backend="none", requested_shadow=shadow, requested_backdrop=backdrop,
                    shadow="none" if shadow == "none" else "system-managed",
                    backdrop="none", resolved_backdrop="none",
                    native_results={}, reason=[], visual_verified=False)

    def get_status(self):
        """返回诊断副本。applied 仅证明调用成功并读回，不证明人眼可见。"""
        return deepcopy(self.status)

    def forget(self):
        """句柄已销毁或变化，绝不能向可能被系统重用的旧句柄写入。"""
        self.hwnd = 0
        self.frame_applied = False
        self.backdrop_original = None
        self.backdrop_applied = None
        self.request = None

    def ensure_api(self):
        if self.api is None:
            try:
                self.api = DwmApi()
            except (AttributeError, OSError):
                return False
        return True

    def restore(self):
        """归还自己实际设过的属性。其他 HWND 或宿主后来写入的值不触碰。"""
        hwnd = current_handle(self.window)
        if not hwnd or hwnd != self.hwnd:
            self.forget()
            self.status = self.initial_status("none", "none")
            return self.get_status()
        out = self.initial_status("none", "none")
        if self.api is not None:
            out["backend"] = "dwm"
            if self.frame_applied:
                hr = self.api.extend(hwnd, 0)
                out["native_results"]["restore_frame"] = hr
                if hr >= 0:
                    self.frame_applied = False
                else:
                    out["shadow"] = "failed"
                    out["reason"].append("系统未接受扩展边框的恢复请求")
            if self.backdrop_applied is not None:
                hr, value = self.api.get(hwnd, DWMWA_SYSTEMBACKDROP_TYPE)
                out["native_results"]["restore_get"] = hr
                if hr < 0:
                    # 不能确认仍由自己所有，勿盲写；保留事务记录供下一次恢复。
                    out["backdrop"] = "failed"
                    out["reason"].append("系统材质当前状态无法读取")
                elif value != self.backdrop_applied:
                    # 业务在设置之后主动改变属性，归还该属性所有权。
                    self.backdrop_applied = self.backdrop_original = None
                    out["reason"].append("宿主随后更新了系统材质，保留宿主值")
                else:
                    hr = self.api.set(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, self.backdrop_original)
                    out["native_results"]["restore_set"] = hr
                    if hr >= 0:
                        read_hr, read_value = self.api.get(hwnd, DWMWA_SYSTEMBACKDROP_TYPE)
                        out["native_results"]["restore_verify"] = read_hr
                        if read_hr >= 0 and read_value == self.backdrop_original:
                            self.backdrop_applied = self.backdrop_original = None
                        else:
                            out["backdrop"] = "failed"
                            out["reason"].append("系统材质恢复后的属性未能确认")
                    else:
                        out["backdrop"] = "failed"
                        out["reason"].append("系统未接受材质恢复请求")
        if not self.frame_applied and self.backdrop_applied is None:
            self.forget()
        self.request = None
        self.status = out
        return self.get_status()

    def apply(self, *, shadow="light", backdrop="none", frame_owned=False):
        """仅在真实、兼容的 HWND 上按需申请。失败时回到普通 Qt 原生系统行为。"""
        if shadow not in ("none", "light", "enhanced"):
            raise ValueError("shadow must be none, light or enhanced")
        if backdrop not in ("none", *SYSTEM_BACKDROPS):
            raise ValueError("backdrop must be none, mica or acrylic")
        if type(frame_owned) is not bool:
            raise TypeError("frame_owned must be bool")
        hwnd = current_handle(self.window)
        # 默认原生材质关闭、未知边框不归本库所有时完全不扫描业务子控件。
        # 如果此前有本库效果，下面仍会按原 HWND 安全还原。
        native_request = backdrop != "none" or (frame_owned and shadow != "none")
        safe = bool(hwnd and (not native_request or eligible_window(self.window)))
        want_frame = bool(
            safe and frame_owned and shadow != "none"
            and not (self.window.isMaximized() or self.window.isMinimized())
            and not (self.window.windowFlags() & Qt.WindowType.NoDropShadowWindowHint)
        )
        signature = (hwnd, safe, shadow, backdrop, want_frame)
        if signature == self.request:
            return self.get_status()

        # 先完成此前的可逆事务，再请求新配置。即使发现晚到的原生渲染表面也可还原，
        # 但不会在它存在时继续设置新材质/边框。
        if self.frame_applied or self.backdrop_applied is not None:
            settled = self.restore()
            if self.frame_applied or self.backdrop_applied is not None:
                settled["requested_shadow"], settled["requested_backdrop"] = shadow, backdrop
                settled["reason"].append("原有效果尚未还原，未继续修改")
                self.status = settled
                return self.get_status()
        elif self.hwnd != hwnd:
            self.forget()

        self.status = self.initial_status(shadow, backdrop)
        self.request = signature
        out = self.status
        if not safe:
            if backdrop != "none":
                out["backdrop"] = "unsupported"
            if shadow != "none":
                out["shadow"] = "unsupported"
            if shadow != "none" or backdrop != "none":
                out["reason"].append("非 Windows 原生窗口、尚未有句柄或窗口不兼容；保留原行为")
            return self.get_status()
        self.hwnd = hwnd
        if not want_frame and backdrop == "none":
            if shadow != "none":
                out["reason"].append("不改变未知所有权的系统边框及阴影")
            return self.get_status()
        if not self.ensure_api():
            if backdrop != "none":
                out["backdrop"] = "unsupported"
            if want_frame:
                out["shadow"] = "unsupported"
            out["reason"].append("DWM API 不可用")
            return self.get_status()
        out["backend"] = "dwm"
        hr, enabled = self.api.composition()
        out["native_results"]["composition"] = hr
        if not enabled:
            if backdrop != "none":
                out["backdrop"] = "unsupported"
            if want_frame:
                out["shadow"] = "unsupported"
            out["reason"].append("当前会话没有可用的 DWM 合成")
            return self.get_status()

        if want_frame:
            hr = self.api.extend(hwnd, 1)
            out["native_results"]["extend_frame"] = hr
            if hr >= 0:
                self.frame_applied = True
                out["shadow"] = "frame-extended"
                rhr, rvalue = self.api.get(hwnd, DWMWA_NCRENDERING_ENABLED)
                out["native_results"]["nonclient_rendering"] = rhr
                # 启用了非客户区渲染不等价于桌面上实际出现阴影。
                out["nonclient_rendering"] = bool(rvalue) if rhr >= 0 else None
            else:
                out["shadow"] = "failed"
                out["reason"].append("系统不接受边框扩展；保留系统原阴影")
        if backdrop == "none":
            return self.get_status()
        if self.api.build < MIN_BACKDROP_BUILD:
            out["backdrop"] = "unsupported"
            out["reason"].append("系统材质要求 Windows 11 22621 及以上，仍需 DWM API 支持")
            return self.get_status()
        hr, previous = self.api.get(hwnd, DWMWA_SYSTEMBACKDROP_TYPE)
        out["native_results"]["get_backdrop"] = hr
        if hr < 0 or previous is None:
            out["backdrop"] = "unsupported"
            out["reason"].append("不能可靠读取系统材质的旧值")
            return self.get_status()
        target = SYSTEM_BACKDROPS[backdrop]
        if previous != target:
            hr = self.api.set(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, target)
            out["native_results"]["set_backdrop"] = hr
            if hr < 0:
                out["backdrop"] = "failed"
                out["reason"].append("系统拒绝请求的材质")
                return self.get_status()
            self.backdrop_original, self.backdrop_applied = previous, target
        hr, actual = self.api.get(hwnd, DWMWA_SYSTEMBACKDROP_TYPE)
        out["native_results"]["verify_backdrop"] = hr
        if hr >= 0 and actual == target:
            out["backdrop"] = "applied"
            out["resolved_backdrop"] = backdrop
            out["reason"].append("仅已核对原生属性；不透明客户区与系统设置可能使效果不可见")
        else:
            # 此时 set 已成功但无法确认，立即重新设为原值，不宣称已应用。
            if self.backdrop_applied is not None:
                rollback = self.api.set(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, previous)
                out["native_results"]["rollback_backdrop"] = rollback
                if rollback >= 0:
                    self.backdrop_applied = self.backdrop_original = None
            out["backdrop"] = "failed"
            out["reason"].append("材质读回未匹配，未标记为生效")
        return self.get_status()
