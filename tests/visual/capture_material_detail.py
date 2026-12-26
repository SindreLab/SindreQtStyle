"""同一对真实 QPushButton 的正常、悬停和按下实拍；拼版只添加文字、保持原始像素。"""

from argparse import ArgumentParser
from pathlib import Path
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QHBoxLayout, QPushButton, QWidget

from sindreqtstyle import set_theme


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    app = QApplication.instance() or QApplication([])
    sheet = QImage(780, 304, QImage.Format.Format_RGB32)
    sheet.fill(QColor("#F3F4F6"))
    painter = QPainter(sheet)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    for i, (mode, paper, ink, rule) in enumerate((
            ("light", "#F5F4F0", "#242526", "#DCD8D3"),
            ("dark", "#28282C", "#F4F3F1", "#4B4A50"))):
        set_theme("premium", mode=mode, titlebar=False, animation="none")
        win = QWidget()
        win.setWindowTitle("原生按钮状态")
        layout = QHBoxLayout(win)
        a, b = QPushButton("取消"), QPushButton("记录复核")
        b.setProperty("sindreRole", "primary")
        for button in (a,b):
            button.setMinimumWidth(126)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            layout.addWidget(button)
        win.resize(390, 110)
        win.show()
        app.processEvents()
        y = 152*i
        painter.fillRect(0, y, 780, 152, QColor(paper))
        painter.setPen(QColor(ink))
        font = QFont(app.font())
        font.setPointSize(11)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(18, y+27, "Premium   /   " + ("浅色" if mode == "light" else "深色"))
        font.setPointSize(9)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor(rule))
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
                painter.drawImage(x, y+65+38*k, win.grab(button.geometry()).toImage())
                if key == "down":
                    QTest.mouseRelease(button,Qt.MouseButton.LeftButton)
        painter.drawText(18,y+86,"普通按钮")
        painter.drawText(18,y+124,"主要操作")
        win.close()
        app.processEvents()
    painter.end()
    if not sheet.save(str(args.output)):
        raise RuntimeError("无法保存真实按钮实拍。")


if __name__ == "__main__":
    main()
