"""一行主题接入已有桌面应用：原生表单、校验、记录表格和状态栏。"""

from sindreqtstyle import set_theme
from sindreqtstyle._qt import (
    QApplication,
    QDoubleSpinBox,
    QFormLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class InspectionDesk(QMainWindow):
    """不继承主题专用类的样件测量记录工具，仅在内存中处理合成数据。"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("测量记录 · Inspection Desk")
        main = QWidget()
        self.setCentralWidget(main)
        layout = QVBoxLayout(main)
        layout.addWidget(QLabel("定位法兰 / 新增检验记录"))
        fields = QFormLayout()
        self.part = QLineEdit("FIX–104")
        self.diameter = QDoubleSpinBox()
        self.diameter.setRange(.01, 1000)
        self.diameter.setDecimals(2)
        self.diameter.setSuffix(" mm")
        self.diameter.setValue(24.02)
        fields.addRow("工件", self.part)
        fields.addRow("孔径", self.diameter)
        layout.addLayout(fields)
        save = QPushButton("记录测量")
        save.setDefault(True)
        save.clicked.connect(self.record)
        layout.addWidget(save)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["工件", "孔径"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table)
        self.statusBar().showMessage("就绪")
        self.resize(640, 480)

    def record(self):
        name = self.part.text().strip()
        if not name:
            self.part.setFocus()
            self.statusBar().showMessage("先填写工件编号。")
            return
        line = self.table.rowCount()
        self.table.insertRow(line)
        self.table.setItem(line, 0, QTableWidgetItem(name))
        self.table.setItem(line, 1, QTableWidgetItem(self.diameter.text()))
        self.statusBar().showMessage(f"已保存 {line + 1} 条本地记录。")


if __name__ == "__main__":
    app = QApplication([])
    set_theme("modern")
    window = InspectionDesk()
    window.show()
    raise SystemExit(app.exec())
