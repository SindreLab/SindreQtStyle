"""可选 VTK 测量。真实、同尺寸的 Qt 嵌入视窗，避免离屏渲染伪装物理验收。"""

import statistics
import time

from PySide6 import QtWidgets


def measure_vtk(app, style):
    if app.platformName() not in {"xcb", "wayland", "windows", "cocoa"}:
        return {"status": "not_measured", "reason": "QPA is not a desktop window system"}
    try:
        import vtkmodules.vtkInteractionStyle
        import vtkmodules.vtkRenderingOpenGL2
        from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
        from vtkmodules.vtkFiltersSources import vtkSphereSource
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper, vtkRenderer
    except ImportError:
        return {"status": "not_measured", "reason": "optional VTK runtime unavailable"}
    window = QtWidgets.QMainWindow()
    widget = QVTKRenderWindowInteractor(window)
    # 固定渲染视窗本身尺寸，不以窗框尺寸推断像素、帧率。
    widget.setFixedSize(960, 640)
    window.setCentralWidget(widget)
    window.show()
    app.processEvents()
    rw = widget.GetRenderWindow()
    renderer = vtkRenderer()
    rw.AddRenderer(renderer)
    sphere = vtkSphereSource()
    sphere.SetThetaResolution(256)
    sphere.SetPhiResolution(256)
    mapper = vtkPolyDataMapper()
    mapper.SetInputConnection(sphere.GetOutputPort())
    actor = vtkActor()
    actor.SetMapper(mapper)
    renderer.AddActor(actor)
    renderer.ResetCamera()
    widget.Initialize()
    rw.Render()
    try:
        caps = rw.ReportCapabilities()
        gl = [s.strip() for s in caps.splitlines() if s.lower().startswith(("opengl vendor", "opengl renderer", "opengl version"))][:3]
        software = any(s in " ".join(gl).lower() for s in ("llvmpipe", "swiftshader", "softpipe", "software rasterizer"))
        samples = []
        expected_size = tuple(rw.GetSize())
        camera = renderer.GetActiveCamera()
        start_pos, start_focal, start_up = camera.GetPosition(), camera.GetFocalPoint(), camera.GetViewUp()
        for theme in ("native", "studio", "studio", "native", "studio", "native"):
            style.set_theme(theme)
            app.processEvents()
            if tuple(rw.GetSize()) != expected_size:
                return {"status":"not_measured", "reason":"viewport pixels changed across theme switch"}
            camera.SetPosition(*start_pos)
            camera.SetFocalPoint(*start_focal)
            camera.SetViewUp(*start_up)
            for _ in range(8):
                rw.Render()
            rw.WaitForCompletion()
            t0 = time.perf_counter()
            for _ in range(60):
                camera.Azimuth(1)
                rw.Render()
            rw.WaitForCompletion()
            samples.append({"theme": theme, "fps": 60/(time.perf_counter()-t0)})
        native = statistics.median(s["fps"] for s in samples if s["theme"]=="native")
        studio = statistics.median(s["fps"] for s in samples if s["theme"]=="studio")
        return {"status": "measured", "device_class": "software" if software else "verify_gpu_from_driver",
                "driver": gl, "viewport_pixels": list(expected_size), "vtk_backend": rw.GetClassName(),
                "samples":samples,"loss_pct": round(100*(native-studio)/native, 4),
                "note":"synchronized throughput of this scene only, not an interactive CAD certification"}
    finally:
        widget.Finalize()
        window.close()
        window.deleteLater()
        style.set_theme("native")
        app.processEvents()
