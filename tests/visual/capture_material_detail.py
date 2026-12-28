"""同一对真实 QPushButton 的正常、悬停和按下实拍；拼版只添加文字、保持原始像素。"""

from argparse import ArgumentParser
from pathlib import Path
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPalette
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QHBoxLayout, QPushButton, QWidget

from sindreqtstyle import set_theme


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    app = QApplication.instance() or QApplication([])
    sheet = QImage(780, 380, QImage.Format.Format_RGB32)
    sheet.fill(QColor("#F3F4F6"))
    painter = QPainter(sheet)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    for i, mode in enumerate(("light", "dark")):
        set_theme("premium", mode=mode, titlebar=False, animation="none")
        win = QWidget()
        win.setWindowTitle("原生按钮状态")
        layout = QHBoxLayout(win)
        # 采样保留按钮周边像素；避免把相邻按钮的边缘混入状态图。
        layout.setSpacing(24)
        a, b = QPushButton("取消"), QPushButton("记录复核")
        b.setProperty("sindreRole", "primary")
        for button in (a,b):
            button.setMinimumWidth(126)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            layout.addWidget(button)
        win.resize(390, 110)
        win.show()
        app.processEvents()
        y = 190*i
        # Draw the background actually used by this native panel; capture the full
        # pixels around each button, including its corners, rather than pasting a cutout.
        paper = win.palette().color(QPalette.ColorRole.Window)
        ink = win.palette().color(QPalette.ColorRole.WindowText)
        painter.fillRect(0, y, 780, 190, paper)
        painter.setPen(QColor(ink))
        font = QFont(app.font())
        font.setPointSize(11)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(18, y+27, "Premium   /   " + ("浅色" if mode == "light" else "深色"))
        font.setPointSize(9)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(win.palette().color(QPalette.ColorRole.Mid))
        painter.drawLine(18, y+39, 762, y+39)
        painter.setPen(QColor(ink))
        for j,(key,name) in enumerate((("rest","默认"),("hover","悬停"),("down","按下"))):
            x=129+215*j
            painter.drawText(x, y+58, name)
            for k,button in enumerate((a,b)):
                QTest.mouseMove(win,QPoint(2,2))
                if key != "rest":
                    QTest.mouseMove(button,button.rect().center())
                if key == "down":
                    QTest.mousePress(button,Qt.MouseButton.LeftButton)
                    assert button.isDown()
                if key == "hover":
                    assert button.underMouse()
                app.processEvents()
                painter.drawImage(x-7, y+65+55*k, win.grab(button.geometry().adjusted(-7,-7,7,7)).toImage())
                if key == "down":
                    QTest.mouseRelease(button,Qt.MouseButton.LeftButton)
        painter.drawText(18,y+86,"普通按钮")
        painter.drawText(18,y+141,"主要操作")
        win.close()
        app.processEvents()
    painter.end()
    if not sheet.save(str(args.output)):
        raise RuntimeError("无法保存真实按钮实拍。")


if __name__ == "__main__":
    main()
