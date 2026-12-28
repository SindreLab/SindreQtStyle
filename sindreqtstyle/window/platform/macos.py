"""保护 macOS 已与系统标题栏融合的应用，以及原生文档 sheet。"""
from sindreqtstyle._qt import QDialog, QMainWindow, Qt


def requires_native_frame(window) -> bool:
    """保留绑定父窗的文档模态窗口、统一工具栏及系统工具栏按钮。"""
    return (isinstance(window, QDialog) and window.parentWidget() is not None
            and window.windowModality() == Qt.WindowModality.WindowModal
            or bool(window.windowFlags() & Qt.WindowType.MacWindowToolBarButtonHint)
            or isinstance(window, QMainWindow) and window.unifiedTitleAndToolBarOnMac())
