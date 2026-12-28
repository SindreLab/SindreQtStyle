"""真实 VTK 视窗中的合成圆柱；可选依赖 vtk，不会进入主题引擎依赖。

在有图形会话及可用 OpenGL 驱动的机器上执行：
    uv run --with vtk python examples/vtk_app.py
"""

import argparse
import os
import sys

from sindreqtstyle import set_theme
from sindreqtstyle._qt import QApplication, QComboBox, QLabel, QMainWindow, QTimer


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", help="首帧后导出 VTK 渲染窗口的实际 PNG")
    args = parser.parse_args(argv)
    if sys.platform.startswith("linux") and not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        print("VTK 示例需要 X11/Wayland 图形会话和 OpenGL 后端；未在无显示设备上伪造渲染。", file=sys.stderr)
        return 2
    try:
        # 仅可选示例导入 VTK。原生窗口上下文由 Qt 与 VTK 自己管理。
        import vtkmodules.vtkInteractionStyle  # noqa: F401
        import vtkmodules.vtkRenderingOpenGL2  # noqa: F401
        from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
        from vtkmodules.vtkFiltersSources import vtkCylinderSource
        from vtkmodules.vtkIOImage import vtkPNGWriter
        from vtkmodules.vtkRenderingCore import (
            vtkActor,
            vtkPolyDataMapper,
            vtkRenderer,
            vtkWindowToImageFilter,
        )
    except ImportError:
        print("此可选示例需要 vtk。请用 uv run --with vtk python examples/vtk_app.py。",file=sys.stderr)
        return 2
    app = QApplication(sys.argv[:1])
    set_theme("studio")
    window = QMainWindow()
    window.setWindowTitle("工件视图 · VTK")
    window.resize(960,640)
    view = QVTKRenderWindowInteractor(window)
    # 不对 VTK 绘制区设置透明动画、阴影或图形效果。
    window.setCentralWidget(view)
    bar = window.addToolBar("场景")
    bar.addWidget(QLabel(" 工件样例  /  "))
    selector = QComboBox()
    selector.addItems(["Studio","Modern","Premium","Native"])
    selector.currentTextChanged.connect(lambda text: set_theme(text.lower()))
    bar.addWidget(selector)
    source=vtkCylinderSource()
    source.SetRadius(1.1)
    source.SetHeight(.55)
    source.SetResolution(64)
    source.CappingOn()
    mapper=vtkPolyDataMapper()
    mapper.SetInputConnection(source.GetOutputPort())
    actor=vtkActor()
    actor.SetMapper(mapper)
    actor.GetProperty().SetColor(.62,.71,.78)
    actor.GetProperty().SetSpecular(.32)
    actor.GetProperty().SetSpecularPower(22)
    actor.RotateX(18)
    renderer=vtkRenderer()
    renderer.SetBackground(.105,.13,.16)
    renderer.AddActor(actor)
    renderer.ResetCamera()
    rw=view.GetRenderWindow()
    rw.AddRenderer(renderer)
    window.show()
    view.Initialize()
    renderer.ResetCamera()
    rw.Render()
    result=[0]
    if args.capture:
        def save():
            img=vtkWindowToImageFilter()
            img.SetInput(rw)
            img.ReadFrontBufferOff()
            img.Update()
            writer=vtkPNGWriter()
            writer.SetFileName(str(args.capture))
            writer.SetInputConnection(img.GetOutputPort())
            writer.Write()
            result[0]=int(writer.GetErrorCode()!=0)
            app.quit()
        QTimer.singleShot(350, save)
    app.aboutToQuit.connect(view.Finalize)
    return app.exec() or result[0]


if __name__=="__main__":
    raise SystemExit(main())
