"""可逆的 Windows DWM 窗口效果。绝不把局部 QSS 渐变当成系统材质。"""
from __future__ import annotations

import ctypes
import os
import sys
from copy import deepcopy
from ctypes import wintypes
from functools import lru_cache

from sindreqtstyle._qt import (
    QApplication,
    QEvent,
    QObject,
    QPlatformSurfaceEvent,
    Qt,
    QWidget,
    Signal,
    is_valid,
)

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


@lru_cache(maxsize=1)
def window_identity_api():
    """仅在 Windows 请求时绑定当前进程 HWND 身份检查。"""
    try:
        user = ctypes.WinDLL("user32", use_last_error=True)
        user.IsWindow.argtypes = [wintypes.HWND]
        user.IsWindow.restype = wintypes.BOOL
        user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        user.GetWindowThreadProcessId.restype = wintypes.DWORD
        user.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        user.GetAncestor.restype = wintypes.HWND
        return user
    except (AttributeError, OSError):
        return None


def is_own_top_level(hwnd):
    """可靠确认 HWND 仍存在、由当前进程拥有且不属于子窗口。"""
    if not hwnd:
        return False
    user = window_identity_api()
    if user is None or not user.IsWindow(hwnd):
        return False
    pid = wintypes.DWORD()
    thread = user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    # GA_ROOT 沿真实父级寻找顶层，不沿 owner，保留独立的模态窗口。
    return bool(thread and pid.value == os.getpid() and int(user.GetAncestor(hwnd, 2) or 0) == hwnd)


def current_handle(window):
    """只读取已创建的 Qt HWND，不因检测而把 QWidget 变成原生控件。

    PyQt5 不公开 internalWinId()，PySide6 在已展示的宿主上也可能返回零。此时只能在
    QWindow 已存在、顶层且 Qt 合成器已实际 expose 的条件下读其平台 id。
    QWindow.winId() 只在平台窗口未创建时才会创建它；expose 是已创建的证据。
    未显示或不再 expose 时不走此路径，也不用可能返回父 HWND 的 effectiveWinId。
    """
    if (sys.platform != "win32" or QApplication.platformName() != "windows"
            or not isinstance(window, QWidget) or not is_valid(window) or not window.isWindow()):
        return 0
    internal_id = getattr(window, "internalWinId", None)
    widget_id = int(internal_id() or 0) if internal_id else 0
    if widget_id and is_own_top_level(widget_id):
        return widget_id
    surface = window.windowHandle()
    if (not window.isVisible() or surface is None or not is_valid(surface)
            or not surface.isTopLevel() or not surface.isVisible() or not surface.isExposed()):
        return 0
    hwnd = int(surface.winId() or 0)
    return hwnd if is_own_top_level(hwnd) else 0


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


class WindowEffects(QObject):
    """随一个 Decoration 生存；不持有/修改其他窗口，不为状态查询创建 HWND。

    默认只保留宿主系统阴影。frame_owned=True 是调用方的所有权承诺：
    当前 HWND 的扩展 frame margins 为零且在本库使用期间没有其他写入者。
    无法证明时必须为 False；Win32 不提供原扩展 margin 的读取接口。
    """
    ownership_lost = Signal()
    surface_ready = Signal()

    def __init__(self, window, *, api=None):
        super().__init__()
        self.bound_surface = None
        self.bound_destroyed = None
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

    def bind_surface(self):
        """记录已验证 HWND 对应的确切 QWindow，并观察其真实平台表面生命周期。"""
        surface = self.window.windowHandle()
        if surface is None or not is_valid(surface) or not surface.isTopLevel():
            return
        if self.bound_surface is surface:
            return
        self.unbind_surface()
        self.bound_surface = surface
        surface.installEventFilter(self)
        self.bound_destroyed = surface.destroyed.connect(self.surface_object_destroyed)

    def unbind_surface(self):
        surface, self.bound_surface = self.bound_surface, None
        if surface is not None and is_valid(surface):
            if self.bound_destroyed:
                QObject.disconnect(self.bound_destroyed)
            surface.removeEventFilter(self)
        self.bound_destroyed = None

    def surface_object_destroyed(self):
        self.bound_surface = None
        self.bound_destroyed = None
        outstanding = self.frame_applied or self.backdrop_applied is not None
        self.forget()
        if outstanding:
            self.status = self.initial_status("none", "none")
            self.status["reason"].append("QWindow 已销毁；未向失去身份的 HWND 写入，不声称已恢复旧属性")
        self.ownership_lost.emit()
        self.surface_ready.emit()

    def eventFilter(self, watched, event):
        if watched is self.bound_surface and event.type() == QEvent.Type.Expose and watched.isExposed():
            self.surface_ready.emit()
        if (watched is self.bound_surface and event.type() == QEvent.Type.PlatformSurface
                and event.surfaceEventType() == QPlatformSurfaceEvent.SurfaceEventType.SurfaceAboutToBeDestroyed):
            # 在原平台表面真正销毁之前还原。其后即使 HWND 数值被系统复用也不再写旧记录。
            self.restore()
            self.forget()
            self.ownership_lost.emit()
            self.surface_ready.emit()
        return False

    def known_handle(self):
        """恢复时允许使用同一仍有效 QWindow 生命周期内已证实的 HWND。

        这不是仅凭缓存数字猜句柄：平台销毁事件和 QObject 销毁都会同步清除绑定；
        必须仍是本宿主的同一真实 QWindow，并经 Win32 重新验证窗口身份。
        """
        live = current_handle(self.window)
        if live:
            return live
        surface = self.bound_surface
        if (self.hwnd and surface is not None and is_valid(surface)
                and is_valid(self.window) and self.window.windowHandle() is surface
                and is_own_top_level(self.hwnd)):
            return self.hwnd
        return 0

    def forget(self):
        """句柄已销毁或变化，绝不能向可能被系统重用的旧句柄写入。"""
        self.unbind_surface()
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

    def restore(self, *, keep_surface=False):
        """归还自己实际设过的属性。无法核对的旧 HWND 不动，状态明确报告。"""
        hwnd = self.known_handle()
        if not hwnd or hwnd != self.hwnd:
            out = self.initial_status("none", "none")
            outstanding = self.frame_applied or self.backdrop_applied is not None
            surface = self.bound_surface
            ambiguous = (not hwnd and surface is not None and is_valid(surface)
                         and is_valid(self.window) and self.window.windowHandle() is surface)
            if outstanding:
                out["shadow"] = "failed" if self.frame_applied else out["shadow"]
                out["backdrop"] = "failed" if self.backdrop_applied is not None else out["backdrop"]
                out["reason"].append("旧平台表面已变化或不能证明仍属本窗口；未向未知 HWND 写入恢复")
            if ambiguous and outstanding:
                # 未验证绝不盲写，保留原事务供恢复事件后再次核验。
                self.request = None
            else:
                self.forget()
            self.status = out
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
        if not self.frame_applied and self.backdrop_applied is None and not keep_surface:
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

        restored_results = {}
        # 先完成此前的可逆事务，再请求新配置。即使发现晚到的原生渲染表面也可还原，
        # 但不会在它存在时继续设置新材质/边框。
        if self.frame_applied or self.backdrop_applied is not None:
            keep = bool(frame_owned and self.hwnd and self.known_handle() == self.hwnd)
            settled = self.restore(keep_surface=keep)
            restored_results = settled["native_results"]
            if self.frame_applied or self.backdrop_applied is not None:
                settled["requested_shadow"], settled["requested_backdrop"] = shadow, backdrop
                settled["reason"].append("原有效果尚未还原，未继续修改")
                self.status = settled
                return self.get_status()
        elif self.hwnd != hwnd and not (frame_owned and not hwnd and self.hwnd
                                      and self.known_handle() == self.hwnd):
            self.forget()

        self.status = self.initial_status(shadow, backdrop)
        self.request = signature
        out = self.status
        out["native_results"].update(restored_results)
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
        # 只在确有原生效果请求时绑定，不在默认主题启动全局跟踪或扫描。
        self.bind_surface()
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
