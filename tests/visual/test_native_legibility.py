"""真实原生控件的双背景文字、选择轮廓和方向验收；直接运行可导出原图及像素报告。"""

import argparse
import json
import os
from functools import lru_cache
from pathlib import Path

import PySide6
import pytest
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from sindreqtstyle import set_theme

PRESETS = ("modern", "premium", "studio")
MODES = ("light", "dark")
DIR = C.Qt.LayoutDirection
ORIENT = C.Qt.Orientation


@lru_cache(maxsize=8192)
def brightness(rgb):
    """独立按实际像素计算亮度，不引用被测颜色派生函数。"""
    v = G.QColor.fromRgb(rgb).getRgbF()[:3]
    values = [n/12.92 if n <= .04045 else ((n+.055)/1.055)**2.4 for n in v]
    return sum(a*b for a, b in zip(values, (.2126, .7152, .0722)))


def ratio(a, b):
    dark, light = sorted((brightness(a), brightness(b)))
    return (light + .05) / (dark + .05)


def text_samples(bar):
    """仅开关原生文字，对比两张真实截帧。分组统计字芯最高实测反差，不把抗锯齿外缘当正文。"""
    bar.setTextVisible(False)
    blank = bar.grab().toImage()
    bar.setTextVisible(True)
    image = bar.grab().toImage()
    vertical = bar.orientation() == ORIENT.Vertical
    reverse = bar.invertedAppearance() ^ (vertical or bar.layoutDirection() == DIR.RightToLeft)
    width, height = image.width(), image.height()
    pa, pb = ((width//2, 3), (width//2, height-4)) if vertical else ((3, height//2), (width-4, height//2))
    fill, track = (blank.pixel(*pb), blank.pixel(*pa)) if reverse else (blank.pixel(*pa), blank.pixel(*pb))
    zones = {fill: [], track: []}
    points = []
    for y in range(1, height-1):
        for x in range(1, width-1):
            fg, bg = image.pixel(x,y), blank.pixel(x,y)
            if fg != bg and bg in zones:
                zones[bg].append(ratio(fg,bg))
                points.append((x,y))
    bbox = None if not points else [min(x for x,y in points), min(y for x,y in points),
                                    max(x for x,y in points), max(y for x,y in points)]
    return dict(fill=G.QColor.fromRgb(fill).name(), track=G.QColor.fromRgb(track).name(),
                text_on_fill=max(zones[fill],default=None), text_on_track=max(zones[track],default=None),
                fill_track=ratio(fill,track), text_bbox=bbox)


def outline_score(widget):
    """在 Qt 给出的真实指示器矩形中测量圆环/方框相对于内底色的对比。"""
    opt = W.QStyleOptionButton()
    widget.initStyleOption(opt)
    part = (W.QStyle.SubElement.SE_RadioButtonIndicator if isinstance(widget,W.QRadioButton)
            else W.QStyle.SubElement.SE_CheckBoxIndicator)
    box = widget.style().subElementRect(part,opt,widget)
    image = widget.grab().toImage()
    dpr = image.devicePixelRatio()
    start_x, start_y = round(box.x()*dpr), round(box.y()*dpr)
    width, height = round(box.width()*dpr), round(box.height()*dpr)
    bg = image.pixel(start_x+width//2, start_y+height//2)
    values = [ratio(image.pixel(x,y),bg) for x in range(start_x,start_x+width)
              for y in range(start_y,start_y+height)]
    return max(values)


@pytest.fixture
def app():
    a = W.QApplication.instance() or W.QApplication([])
    yield a
    set_theme("native")


@pytest.mark.parametrize("name", PRESETS)
@pytest.mark.parametrize("mode", MODES)
def test_legible_native_indicators_and_split_text(app, name, mode):
    set_theme(name,mode=mode,titlebar=False,animation="none")
    for cls in (W.QCheckBox,W.QRadioButton):
        box = cls("Section")
        box.resize(120,32)
        box.setFocusPolicy(C.Qt.FocusPolicy.NoFocus)
        box.ensurePolished()
        assert outline_score(box) >= 3
    bar = W.QProgressBar()
    bar.resize(218,28)
    bar.setFormat("%p% · %v/%m")
    for rtl, inv in ((False,False),(True,False),(False,True),(True,True)):
        bar.setLayoutDirection(DIR.RightToLeft if rtl else DIR.LeftToRight)
        bar.setInvertedAppearance(inv)
        for value in (10,50,90):
            bar.setValue(value)
            record = text_samples(bar)
            assert record["fill_track"] >= 3, (name,mode,record)
            for key in (("text_on_fill","text_on_track") if value == 50 else
                        ("text_on_track",) if value == 10 else ("text_on_fill",)):
                assert record[key] is not None and record[key] >= 4.5, (name,mode,value,rtl,inv,record)
    bar.close()


@pytest.mark.parametrize("name",PRESETS)
@pytest.mark.parametrize("mode",MODES)
def test_vertical_format_two_reading_directions_and_disabled(app,name,mode,record_testsuite_property):
    set_theme(name,mode=mode,titlebar=False,animation="none")
    bar = W.QProgressBar()
    bar.resize(26,240)
    bar.setOrientation(ORIENT.Vertical)
    bar.setRange(10,90)
    bar.setValue(50)
    bar.setFormat("Processing %v / %m")
    measured = {False: [], True: []}
    for direction in W.QProgressBar.Direction:
        bar.setTextDirection(direction)
        for inv in (False,True):
            bar.setInvertedAppearance(inv)
            for enabled in (False,True):
                bar.setEnabled(enabled)
                result = text_samples(bar)
                if result["text_bbox"] is None:
                    if app.platformName().lower() == "offscreen":
                        pytest.skip("offscreen QPA does not expose vertical progress text pixels")
                    pytest.fail(("vertical progress text was not visible on the active QPA", result))
                x,y,r,b=result["text_bbox"]
                dpr = bar.devicePixelRatioF()
                assert 0 < x <= r < round(bar.width()*dpr) and b-y > 55*dpr, (direction,inv,enabled,result)
                assert min(result["text_on_fill"], result["text_on_track"]) >= 4.5, (
                    name,mode,direction,inv,enabled,result)
                assert result["fill_track"] >= 3, (name,mode,direction,inv,enabled,result)
                assert bar.value()==50 and bar.text()=="Processing 50 / 80"
                measured[enabled].append((result["text_on_fill"], result["text_on_track"], result["fill_track"]))
    # 保留每种实际 QPA 最弱的像素；通过的 CI 也可由 JUnit 工件复核，而非只看阈值。
    for enabled, readings in measured.items():
        key = f"progress.{app.platformName()}.{name}.{mode}.{'enabled' if enabled else 'disabled'}"
        for field, column in zip(("text_on_fill", "text_on_track", "fill_track"), zip(*readings)):
            record_testsuite_property(f"{key}.{field}", f"{min(column):.6f}")


@pytest.mark.parametrize("mode,accent", (("light","#F8F9FB"),("dark","#1D2127"),
                                        ("light","#FFFF00"),("dark","#000000")))
def test_custom_brand_near_track_and_extreme_accents(app,mode,accent):
    """品牌色接近轨道时仅调整进度填充，不改变可供业务读取的原始 accent。"""
    from sindreqtstyle import get_color
    set_theme("modern",mode=mode,accent=accent,titlebar=False,animation="none")
    bar=W.QProgressBar()
    bar.resize(216,30)
    bar.setValue(50)
    bar.setFormat("Exporting: %p% · %v/%m")
    result=text_samples(bar)
    assert get_color("accent").upper()==accent
    assert min(result["text_on_fill"],result["text_on_track"]) >= 4.5, result
    assert result["fill_track"] >= 3
    bar.setRange(0,0)
    from sindreqtstyle.style.engine import native_progress_label
    assert not native_progress_label(bar)


def test_host_custom_bar_is_not_repainted(app):
    """局部画法、业务自绘和 native 还原不交由主题分区重画。"""
    from sindreqtstyle.style.engine import native_progress_label
    set_theme("modern",mode="dark",animation="none",titlebar=False)
    bar = W.QProgressBar()
    bar.setValue(50)
    assert native_progress_label(bar)
    bar.setStyleSheet("QProgressBar { color: white; background: navy; }")
    assert not native_progress_label(bar)
    class Custom(W.QProgressBar):
        pass
    own = Custom()
    own.setValue(50)
    assert not native_progress_label(own)
    bar.setStyleSheet("")
    bar.setTextVisible(False)
    assert not native_progress_label(bar)
    bar.setTextVisible(True)
    set_theme("native")
    assert not native_progress_label(bar)


def test_contextual_open_save_icons_and_native_restore(app):
    """只影响新请求的标准语义图标；显式业务 QAction 和 native 还原不受到污染。"""
    from importlib.resources import files
    probe = W.QPushButton()
    entry = ((W.QStyle.StandardPixmap.SP_DialogOpenButton,"folder"),
             (W.QStyle.StandardPixmap.SP_DialogSaveButton,"save"))
    def fetch(symbol):
        return probe.style().standardIcon(symbol,None,probe)
    originals = [fetch(symbol).pixmap(20,20).toImage() for symbol,_ in entry]
    supplied = G.QPixmap(18,18)
    supplied.fill(G.QColor("#CC2255"))
    action = G.QAction(G.QIcon(supplied),"From host",probe)
    explicit = action.icon().cacheKey()
    for mode in MODES:
        set_theme("premium",mode=mode,titlebar=False,animation="none")
        probe.ensurePolished()
        for symbol,asset in entry:
            icon = fetch(symbol)
            pixmap = icon.pixmap(20,20).toImage()
            ink = "light-ink" if mode=="dark" else "dark-ink"
            expected = G.QIcon(str(files("sindreqtstyle.icons").joinpath(ink,asset+".svg")))
            assert pixmap == expected.pixmap(20,20).toImage()
            assert icon.pixmap(20,20,G.QIcon.Mode.Disabled).toImage() != pixmap
        assert action.icon().cacheKey() == explicit
    set_theme("native")
    assert [fetch(symbol).pixmap(20,20).toImage() for symbol,_ in entry] == originals


def create_panel(app,name,mode):
    set_theme(name,mode=mode,titlebar=False,animation="none")
    w = W.QWidget()
    w.setWindowTitle("原生控件可读性")
    layout = W.QVBoxLayout(w)
    layout.setContentsMargins(18,12,18,12)
    layout.setSpacing(7)
    title = W.QLabel(name.title()+"   /   "+("浅色" if mode=="light" else "深色"))
    font = title.font()
    font.setBold(True)
    font.setPointSize(12)
    title.setFont(font)
    layout.addWidget(title)
    bars = []
    for percent in (10,50,90):
        bar = W.QProgressBar()
        bar.setValue(percent)
        bar.setFixedHeight(24)
        layout.addWidget(bar)
        bars.append(bar)
    row = W.QHBoxLayout()
    radio = W.QRadioButton("正视"); check = W.QCheckBox("剖面")
    selected = W.QCheckBox("尺寸"); selected.setChecked(True)
    for box in (radio, check, selected):
        box.setFocusPolicy(C.Qt.FocusPolicy.NoFocus)
        row.addWidget(box)
    row.addStretch()
    layout.addLayout(row)
    w.setFixedSize(332,174)
    w.show()
    app.processEvents()
    data = {str(b.value()):text_samples(b) for b in bars}
    data["radio_outline"] = outline_score(radio)
    data["check_outline"] = outline_score(check)
    picture = w.grab().toImage()
    w.close()
    return picture,data


def main():
    """从已安装 wheel 生成同一组真实控件的六个原始窗口以及无缩放对照图。"""
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    app=W.QApplication.instance() or W.QApplication([])
    report=dict(pyside=PySide6.__version__,qt=C.qVersion(),qpa=app.platformName(),
                dpr=app.primaryScreen().devicePixelRatio(),platform=os.sys.platform,cases={})
    images=[]
    for mode in MODES:
        for name in PRESETS:
            pic,record=create_panel(app,name,mode)
            key=name+"-"+mode
            assert pic.save(str(args.output/(key+".png")))
            images.append(pic)
            report["cases"][key]=record
    report["interpretation"]="逐区最高实测字芯像素反差，不把抗锯齿边缘像素作为实心前景；静态截图不是动效或人审。"
    (args.output/"legibility.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    w,h=images[0].width(),images[0].height()
    sheet=G.QImage(3*w,2*h,G.QImage.Format.Format_RGB32)
    painter=G.QPainter(sheet)
    for i,image in enumerate(images):
        # 纯 Qt 原图无重绘、无缩放，仅将六个窗口拼成两行。
        image.setDevicePixelRatio(1)
        painter.drawImage(w*(i%3),h*(i//3),image)
    painter.end()
    assert sheet.save(str(args.output/"native-legibility.png"))
    set_theme("native")


if __name__=="__main__":
    main()
