"""Linux 系统窗口按公开的 Qt 标志识别，Wayland 不手动修改坐标。"""
from sindreqtstyle._qt import Qt


def requires_native_frame(window, platform: str) -> bool:
    """保留绕过窗口管理器的窗口，以及桌面、Dock、通知等 X11 原生角色。"""
    if window.windowFlags() & Qt.WindowType.BypassWindowManagerHint:
        return True
    wa = Qt.WidgetAttribute
    return platform == "xcb" and any(window.testAttribute(t) for t in (
        wa.WA_X11NetWmWindowTypeDesktop, wa.WA_X11NetWmWindowTypeDock,
        wa.WA_X11NetWmWindowTypeToolBar, wa.WA_X11NetWmWindowTypeNotification,
        wa.WA_X11NetWmWindowTypeDND, wa.WA_X11NetWmWindowTypePopupMenu,
    ))
