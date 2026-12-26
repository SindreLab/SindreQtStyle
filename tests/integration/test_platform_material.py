"""DWM 事务与真实 HWND 范围验收；mock 分支不作为 Windows 实机证明。"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import json
import os
import sys

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QWidget

from sindreqtstyle.window.platform import material


class DwmStub:
    """模拟 HRESULT 及属性所有权，仅用于关键分支可重复的事务测试。"""

    def __init__(self, *, build=22621, composition=True):
        self.build = build
        self.composed = composition
        self.get_hr = 0
        self.set_hr = 0
        self.extend_hr = 0
        self.verify_mismatch = False
        self.value = 4  # 可恢复任意宿主旧值，而不猜测 AUTO/NONE
        self.calls = []

    def composition(self):
        self.calls.append(("composition",))
        return 0, self.composed

    def get(self, hwnd, attribute):
        self.calls.append(("get", hwnd, attribute))
        if self.get_hr < 0:
            return self.get_hr, None
        value = 1 if attribute == material.DWMWA_NCRENDERING_ENABLED else self.value
        if self.verify_mismatch and self.calls.count(("get", hwnd, attribute)) == 2:
            value = 99
        return 0, value

    def set(self, hwnd, attribute, value):
        self.calls.append(("set", hwnd, attribute, value))
        if self.set_hr >= 0:
            self.value = value
        return self.set_hr

    def extend(self, hwnd, size):
        self.calls.append(("extend", hwnd, size))
        return self.extend_hr


@pytest.fixture
def app():
    """不启动第二个 QApplication。"""
    return QApplication.instance() or QApplication([])


@pytest.fixture
def controlled(app, monkeypatch):
    """事务测试使用显式 stub；不在真实原生窗口上伪造句柄。"""
    window = QWidget(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
    native = DwmStub()
    handle = [1024]
    safe = [True]
    monkeypatch.setattr(material, "current_handle", lambda _: handle[0])
    monkeypatch.setattr(material, "eligible_window", lambda _: safe[0])
    return material.WindowEffects(window, api=native), native, handle, safe


def test_unknown_frame_ownership_never_changes_margins(controlled):
    effects, api, _, _ = controlled
    assert effects.apply()["shadow"] == "system-managed"
    assert api.calls == []
    assert effects.apply(shadow="enhanced", backdrop="mica")["backdrop"] == "applied"
    assert effects.get_status()["visual_verified"] is False
    assert not any(call[0] == "extend" for call in api.calls)
    effects.restore()
    assert api.value == 4


def test_default_path_does_not_scan_business_widgets(controlled, monkeypatch):
    effects, api, _, _ = controlled

    def fail_if_scanned(_):
        pytest.fail("default opaque theme must not inspect native rendering surfaces")

    monkeypatch.setattr(material, "eligible_window", fail_if_scanned)
    assert effects.apply(shadow="light")["shadow"] == "system-managed"
    assert api.calls == []


def test_owned_frame_and_material_are_reversible(controlled):
    effects, api, handle, _ = controlled
    first = effects.apply(frame_owned=True, backdrop="mica")
    assert first["shadow"] == "frame-extended"
    assert first["backdrop"] == "applied"
    assert first["resolved_backdrop"] == "mica"
    count = len(api.calls)
    assert effects.apply(frame_owned=True, backdrop="mica") == first
    assert len(api.calls) == count
    copy = effects.get_status()
    copy["native_results"]["composition"] = -900
    assert effects.get_status()["native_results"]["composition"] == 0
    restored = effects.restore()
    assert ("extend", handle[0], 0) in api.calls
    assert ("set", handle[0], material.DWMWA_SYSTEMBACKDROP_TYPE, 4) in api.calls
    assert restored["native_results"]["restore_verify"] == 0 and api.value == 4


def test_previous_host_value_is_not_guessed_or_overwritten(controlled):
    effects, api, _, _ = controlled
    api.get_hr = -1
    assert effects.apply(backdrop="mica")["backdrop"] == "unsupported"
    assert not any(call[0] == "set" for call in api.calls)
    effects.restore()
    api.get_hr = 0
    assert effects.apply(backdrop="acrylic")["resolved_backdrop"] == "acrylic"
    api.value = 1  # 宿主在本库生效后主动改变了 DWM 属性
    count = sum(call[0] == "set" for call in api.calls)
    effects.restore()
    assert api.value == 1
    assert sum(call[0] == "set" for call in api.calls) == count


def test_handle_change_or_new_native_surface_stops_effects(controlled):
    effects, api, handle, safe = controlled
    effects.apply(frame_owned=True, backdrop="mica")
    handle[0] = 4096
    count = len(api.calls)
    effects.restore()
    assert len(api.calls) == count  # 不触碰旧 HWND，避免复用后写入别的窗口
    api.value = 0
    effects.apply(frame_owned=True, backdrop="mica")
    # 业务后来创建 VTK/GL。恢复旧效果准许，继续设新效果禁止。
    safe[0] = False
    status = effects.apply(frame_owned=True, backdrop="acrylic")
    assert status["backdrop"] == "unsupported"
    assert api.value == 0
    assert ("set", handle[0], material.DWMWA_SYSTEMBACKDROP_TYPE, 3) not in api.calls


def test_unsupported_and_failed_hresult_do_not_claim_visual_success(controlled):
    effects, api, _, _ = controlled
    api.build = 20348
    result = effects.apply(backdrop="mica")
    assert result["backdrop"] == "unsupported"
    assert not any(call[0] == "set" for call in api.calls)
    effects.restore()
    api.build = 22621
    api.composed = False
    result = effects.apply(backdrop="mica", frame_owned=True)
    assert result["shadow"] == "unsupported" and result["backdrop"] == "unsupported"
    effects.restore()
    api.composed = True
    api.set_hr = -1
    api.extend_hr = -2
    result = effects.apply(backdrop="acrylic", frame_owned=True)
    assert result["native_results"]["set_backdrop"] == -1
    assert result["native_results"]["extend_frame"] == -2
    assert result["shadow"] == "failed" and result["backdrop"] == "failed"
    assert result["visual_verified"] is False


def test_mismatched_readback_rolls_back(controlled):
    effects, api, _, _ = controlled
    api.verify_mismatch = True
    result = effects.apply(backdrop="mica")
    assert result["backdrop"] == "failed" and result["resolved_backdrop"] == "none"
    assert result["native_results"]["rollback_backdrop"] == 0 and api.value == 4


def test_other_platform_and_hidden_window_not_forced_native(app):
    widget = QWidget(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
    # 获取原有状态而不是调用 winId() 创建句柄。
    assert int(widget.internalWinId() or 0) == 0
    effects = material.WindowEffects(widget)
    assert effects.apply(backdrop="mica", frame_owned=True)["backdrop"] == "unsupported"
    assert int(widget.internalWinId() or 0) == 0
    effects.restore()


@pytest.mark.skipif(sys.platform != "win32", reason="requires Windows DWM")
def test_real_hwnd_native_requests_and_restoration(app, capsys):
    """真实 Windows QPA/新建专属 HWND；记录 HRESULT，物理视觉效果不由此断言。"""
    if app.platformName() != "windows":
        pytest.skip("requires native Windows QPA, not offscreen")
    api = material.DwmApi()
    widget = QWidget(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
    widget.setWindowTitle("Dedicated DWM acceptance")
    widget.resize(320, 180)
    widget.show()
    app.processEvents()
    hwnd = material.current_handle(widget)
    assert hwnd != 0
    effects = material.WindowEffects(widget, api=api)
    # 实际 HWND 和本进程会话 ID 便于区分 RDP/CI 的会话证据。只读本进程系统信息。
    session = wintypes.DWORD()
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.ProcessIdToSessionId.argtypes = [wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    kernel.ProcessIdToSessionId.restype = wintypes.BOOL
    session_id = session.value if kernel.ProcessIdToSessionId(os.getpid(), ctypes.byref(session)) else None
    receipt = dict(build=api.build, platform=app.platformName(), hwnd=hwnd,
                   session_id=session_id, visual_verified=False)
    try:
        # 这是本测试独占、刚创建的顶层 HWND。声明已知 margin 所有权，
        # 不以本测试推断任何第三方业务窗口具有相同初始状态。
        composition_hr, composition = api.composition()
        receipt["composition"] = [composition_hr, composition]
        if api.build >= material.MIN_BACKDROP_BUILD and composition:
            get_hr, previous = api.get(hwnd, material.DWMWA_SYSTEMBACKDROP_TYPE)
        else:
            get_hr, previous = None, None
        receipt["baseline"] = [get_hr, previous]
        for backdrop in ("mica", "acrylic"):
            result = effects.apply(frame_owned=True, backdrop=backdrop)
            receipt[backdrop] = result
            assert result["visual_verified"] is False
            if composition:
                assert "extend_frame" in result["native_results"]
                if result["native_results"]["extend_frame"] >= 0:
                    assert result["shadow"] == "frame-extended"
            else:
                assert result["shadow"] == "unsupported"
            if previous is None:
                assert result["backdrop"] == "unsupported"
            elif result["native_results"].get("set_backdrop", 0) >= 0:
                assert result["backdrop"] == "applied", result
                read_hr, actual = api.get(hwnd, material.DWMWA_SYSTEMBACKDROP_TYPE)
                assert read_hr >= 0 and actual == material.SYSTEM_BACKDROPS[backdrop]
            restored = effects.restore()
            receipt[f"{backdrop}_restore"] = restored
            if result["shadow"] == "frame-extended":
                assert restored["native_results"]["restore_frame"] >= 0
            if previous is not None and result["backdrop"] == "applied":
                read_hr, actual = api.get(hwnd, material.DWMWA_SYSTEMBACKDROP_TYPE)
                assert read_hr >= 0 and actual == previous
        with capsys.disabled():
            # -I 忽略 PYTHONUTF8；Windows runner 的 stdout 可能仍使用传统代码页。
            # ASCII JSON 转义保留中文说明和 HRESULT，并可无损反解析。
            encoded = json.dumps(receipt, ensure_ascii=True)
            assert encoded.isascii() and json.loads(encoded) == receipt
            print("DWM_REAL_HWND_RESULT", encoded, flush=True)
    finally:
        effects.restore()
        widget.close()
