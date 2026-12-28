"""示例的独立线性图标、主题缩略图与蓝色材质。所有绘制仅依赖 Qt。"""

from design import mix
from sindreqtstyle._qt import QtCore as C
from sindreqtstyle._qt import QtGui as G
from sindreqtstyle._qt import QtSvg
from sindreqtstyle._qt import QtWidgets as W

Qt = C.Qt
A = Qt.AlignmentFlag
R = C.QRectF
P = C.QPointF
Q = G.QColor
NO = Qt.PenStyle.NoPen
EMPTY = Qt.BrushStyle.NoBrush
AA = G.QPainter.RenderHint.Antialiasing
PATH = {
    "folder": "M2.75 7V5.5A1.75 1.75 0 0 1 4.5 3.75h5l2.6 3h7.4A1.75 1.75 0 0 1 21.25 8.5v9.75A1.75 1.75 0 0 1 19.5 20H4.5a1.75 1.75 0 0 1-1.75-1.75ZM3 9h18",
    "star": "m12 2.7 2.95 6 6.62.96-4.79 4.65 1.13 6.6L12 17.8l-5.91 3.11 1.13-6.6-4.79-4.65 6.62-.96Z",
    "time": "M4 8a9 9 0 1 1-.6 7M3.5 3.7V9H9m3-2v5l3.5 2.1",
    "trash": "M3.5 6h17M6 6l1 13a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-13M9 6V3h6v3m-5 4 .3 7M14 10l-.3 7",
    "palette": "M12 3a9 9 0 0 0 0 18c2 0 2.3-1.45 1.5-2.7-1.25-1.92-.15-3.55 1.9-3.55H18c2.1 0 3-1.7 3-3.6C21 6.7 16.9 3 12 3ZM7.1 10h.2M10.25 7.3h.2M14.5 7.3h.2M17.4 10h.2",
    "keyboard": "M4 5h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2Zm2 4h.2M10 9h.2M14 9h.2M18 9h.2M6 12h.2M10 12h.2M14 12h.2M18 12h.2M8.5 15.5h7",
    "export": "M12 15V3m-4 4 4-4 4 4M4 13v5q0 2 2 2h12q2 0 2-2v-5",
    "search": "M17.5 10.5a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-1.8 5.2 5 5",
    "plus": "M5 12h14M12 5v14",
    "more": "M5 12h.3M12 12h.3M19 12h.3",
    "check": "M4.5 12.5 9 17 19.5 6.5",
    "reset": "M4 8a9 9 0 1 1-.2 7M3.7 3v5.8h5.8",
    "moon": "M20.8 14A9.3 9.3 0 0 1 10 3.2a9.1 9.1 0 1 0 10.8 10.8Z",
    "sun": "M16.3 12a4.3 4.3 0 1 1-8.6 0 4.3 4.3 0 0 1 8.6 0ZM12 1.8V4m0 16v2.2M1.8 12H4m16 0h2.2M4.7 4.7l1.6 1.6m11.4 11.4 1.6 1.6M4.7 19.3l1.6-1.6M17.7 6.3l1.6-1.6",
    "system": "M4 4h16q1.5 0 1.5 1.5v10q0 1.5-1.5 1.5H4q-1.5 0-1.5-1.5v-10Q2.5 4 4 4ZM9 21h6M12 17v4",
    "help": "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM9.2 9a2.8 2.8 0 1 1 4.2 2.5Q12 12 12 14M12 17h.1",
    "info": "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 11v5M12 7.7h.1",
    "sort": "M7 4v16m-3-3 3 3 3-3M13 6h8m-8 6h6m-6 6h3",
    "pencil": "M5 15 16 4q1-1 2 0l2 2q1 1 0 2L9 19l-5 1Zm9-9 4 4",
}


def icon(name, tint, size=20):
    w = 2.85 if name == "more" else 1.75 if name in ("check", "palette") else 1.65
    if name == "brand":
        body = '<defs><linearGradient id="a" x1="0%" y1="0%" x2="100%" y2="100%"><stop stop-color="#65CEFF"/><stop offset=".6" stop-color="#2980FF"/><stop offset="1" stop-color="#1757DB"/></linearGradient><linearGradient id="b" x1="0%" y1="50%" x2="100%" y2="50%"><stop stop-color="#113ABE"/><stop offset="1" stop-color="#3599FF"/></linearGradient></defs><path d="M2 8.6 8.2 2h14l-6.3 6.6H9l6.6 6.8H8.5Z" fill="url(#a)"/><path d="M2 22l6.4-6.6H15L8.4 8.6h7.2l6.4 6.8-6.2 6.6Z" fill="url(#b)"/>'
    else:
        body = f'<path d="{PATH[name]}" fill="none" stroke="{tint}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>'
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">{body}</svg>'
    rend = QtSvg.QSvgRenderer(svg.encode())
    result = G.QIcon()
    for dpr in (1, 2):
        pm = G.QPixmap(size * dpr, size * dpr)
        pm.fill(Qt.GlobalColor.transparent)
        p = G.QPainter(pm)
        rend.render(p)
        p.end()
        pm.setDevicePixelRatio(dpr)
        for mode in (G.QIcon.Mode.Normal, G.QIcon.Mode.Selected, G.QIcon.Mode.Active):
            result.addPixmap(pm, mode)
    return result


def grad(x, y, x2, y2, *tones):
    brush = G.QLinearGradient(x, y, x2, y2)
    for j, c in enumerate(tones):
        brush.setColorAt(j / (len(tones) - 1), Q(c))
    return brush


def glow(p, x, y, r, color, opacity):
    k = Q(color)
    k.setAlphaF(opacity)
    a = G.QRadialGradient(x, y, r)
    a.setColorAt(0, k)
    k.setAlpha(0)
    a.setColorAt(1, k)
    p.setBrush(a)
    p.setPen(NO)
    p.drawEllipse(P(x, y), r, r)


def waves(p, w, h, alpha, night=False):
    p.save()
    p.scale(w / 260, h / 180)
    for k in range(4):
        d = G.QPainterPath(P(-10, 90 + k * 25))
        d.cubicTo(85, 130 + k * 23, 132, 38 + k * 42, 278, 12 + k * 21)
        d.lineTo(278, 190)
        d.lineTo(-10, 190)
        d.closeSubpath()
        color = Q(["#76C9FF", "#6084FE", "#BDDFFF", "#D2EEFF"][k])
        color.setAlphaF(alpha * [0.45, 0.8, 0.85, 0.5][k])
        p.setBrush(grad(0, 80, 220, 145, Q(255, 255, 255, 0), color))
        p.setPen(
            G.QPen(
                Q(195, 231, 255, int(180 * alpha))
                if night
                else Q(255, 255, 255, int(228 * alpha)),
                0.9,
            )
        )
        p.drawPath(d)
    p.restore()


class Rail(W.QWidget):
    def paintEvent(self, e):
        t = self.theme
        w, h = self.width(), self.height()
        p = G.QPainter(self)
        p.setRenderHint(AA)
        p.fillRect(self.rect(), grad(0, 0, w * 0.4, h, t["rail"], t["rail2"]))
        if t.glass:
            glow(p, w * 0.82, h * 0.31, w * 0.96, "#8ACDFF", 0.13 if t.dark else 0.29)
            glow(p, -26, h * 0.67, w * 1.15, "#ADA1FF", 0.17 if t.dark else 0.25)
            glow(p, w, h * 0.68, w * 1.03, "#C4F1FF", 0.06 if t.dark else 0.46)
            p.translate(0, h - 256)
            waves(p, w, 256, 0.08 if t.dark else 0.25, t.dark)
            p.resetTransform()
        p.fillRect(R(w - 1, 0, 1, h), Q(t["edge"]))
        p.end()


class Preview(W.QAbstractButton):
    """只用于选择主题的三个缩略图，使用 Qt 矢量绘制。"""

    def __init__(self, idx):
        super().__init__()
        self.idx = idx
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(("Modern", "Premium", "Studio")[idx])
        self.setSizePolicy(W.QSizePolicy.Policy.Expanding, W.QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def paintEvent(self, e):
        t, i = self.theme, self.idx
        p = G.QPainter(self)
        p.setRenderHint(AA)
        w, h = self.width(), self.height()
        r = t.radius + 4

        def rect(x, y, width, height, radius, background, border=None, bw=1):
            p.setPen(G.QPen(Q(border), bw) if border else NO)
            p.setBrush(Q(background) if isinstance(background, str) else background)
            p.drawRoundedRect(R(x, y, width, height), radius, radius)

        def path(x, y, width, height, r):
            q = G.QPainterPath()
            q.addRoundedRect(R(x, y, width, height), r, r)
            return q

        selected = self.isChecked()
        edge = (
            t["accent"] if selected else t["muted"] if self.underMouse() else t["edge"]
        )
        rect(1, 1, w - 2, h - 2, r, t["option"], edge, 2 if selected else 1)
        p.save()
        p.setClipPath(path(5, 5, w - 10, h - 10, r - 3))
        p.translate(5, 5)
        w -= 10
        h -= 10
        if i == 0:
            p.fillRect(R(0, 0, w, h), grad(0, 0, w, h, "#CBE5FF", "#EAF6FF", "#B6D7FF"))
            p.setPen(NO)
            p.setBrush(grad(0, 0, w, h, "#88CAFF", "#337AF7"))
            p.drawEllipse(R(-0.35 * w, 0.23 * h, 1.1 * w, 2 * h))
            p.setBrush(grad(w * 0.55, 0.17 * h, 0.8 * w, h, "#93C7FF", "#559BFF"))
            p.drawEllipse(R(0.47 * w, -0.52 * h, w, 1.4 * h))
        if i == 1:
            p.fillRect(R(0, 0, w, h), grad(0, 0, w, h, "#97B3FF", "#CBE8FF", "#8F92F9"))
            glow(p, w * 0.4, h * 0.55, w * 0.51, "#FFFFFF", 0.86)
            glow(p, w * 0.06, h * 0.4, w * 0.24, "#A078FF", 0.64)
            waves(p, w, h, 0.97)
        if i == 2:
            p.fillRect(R(0, 0, w, h), grad(0, 0, w, h, "#182333", "#283D55", "#1A2B43"))
            glow(p, w * 0.85, h * 0.3, w * 0.5, "#4275A5", 0.56)
            p.setPen(G.QPen(Q(153, 202, 244, 35), 0.7))
            for x in range(0, w, 14):
                p.drawLine(x, 0, x, h)
            for y in range(0, h, 14):
                p.drawLine(0, y, w, y)
        p.translate(w * 0.135, h * 0.176)
        p.scale(w * 0.73 / 158, h * 0.88 / 87)
        dark = i == 2
        a, b, c, ink, sel, line, rr = [
            ("#FFFFFF", "#EEF4FF", "#2067EE", "#355887", "#CBDEFF", "#DDE7F5", 7),
            (
                Q(245, 250, 255, 225),
                Q(215, 226, 255, 156),
                "#5F64DF",
                "#555E9E",
                "#C5CEFB",
                "#CCD7F8",
                10,
            ),
            ("#18222F", "#101924", "#59D0E9", "#ABC0D6", "#284657", "#364759", 3),
        ][i]
        for j in (9, 6, 3):
            rect(-j / 2, 2, 158 + j, 92, rr + j / 2, Q(19, 40, 85, 14))
        rect(0, 0, 158, 92, rr, a, "#72899D" if dark else "#FFFFFF", 1)
        p.save()
        p.setClipPath(path(0, 0, 158, 92, rr), Qt.ClipOperation.IntersectClip)
        rect(0, 0, 44, 93, 0, b)
        rect(6, 8, 19, 4, 2, ink)
        rect(5, 20, 34, 10, 2, sel)
        for j in range(4):
            rect(9, 23 + 12 * j, 4, 4, 1, c if j == 0 else ink)
            rect(16, 24 + 12 * j, 17 - (j % 2) * 4, 2.6, 1.2, c if j == 0 else line)
        rect(54, 10, 37, 5, 2, ink)
        rect(125, 8, 23, 9, rr * 0.35, c)
        rect(54, 24, 94, 13, rr * 0.42, (Q(250, 253, 255, 190) if i == 1 else b))
        for j in range(3):
            rect(57, 45 + j * 12, 6, 6, 1.6, c if j == 0 else line)
            rect(69, 46 + j * 12, 35 - 3 * j, 3, 1.4, ink if j == 0 else line)
            rect(121, 46 + j * 12, 25, 3, 1.4, line)
        p.restore()
        p.restore()
        if selected:
            p.setBrush(Q(t["accent"]))
            p.setPen(G.QPen(Q(t["panel"]), 1.5))
            p.drawEllipse(P(self.width() - 21, 21), 10, 10)
            p.setPen(
                G.QPen(
                    Q(t["accent_text"]),
                    1.9,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                    Qt.PenJoinStyle.RoundJoin,
                )
            )
            x = self.width() - 21
            p.drawPolyline(G.QPolygonF([P(x - 4, 21), P(x - 1, 24), P(x + 4.5, 18.5)]))
        if self.hasFocus():
            rect(3, 3, self.width() - 6, self.height() - 6, r - 2, EMPTY, t["focus"], 1)
        p.end()


class Swatch(W.QAbstractButton):
    def __init__(self):
        super().__init__()
        self.setFixedSize(33, 33)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def paintEvent(self, e):
        p = G.QPainter(self)
        p.setRenderHint(AA)
        c = Q(self.color)
        p.setBrush(c)
        p.setPen(NO)
        p.drawEllipse(P(16.5, 16.5), 11.5, 11.5)
        if self.isChecked() or self.hasFocus() or self.underMouse():
            p.setBrush(EMPTY)
            p.setPen(
                G.QPen(
                    Q(self.theme["text"]) if self.hasFocus() else c,
                    1.75 if self.isChecked() else 1,
                )
            )
            p.drawEllipse(P(16.5, 16.5), 14.7, 14.7)
        if self.isChecked():
            p.setPen(
                G.QPen(
                    Q("#122332" if self.theme.dark else "#FFFFFF"),
                    2,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                    Qt.PenJoinStyle.RoundJoin,
                )
            )
            p.drawPolyline(G.QPolygonF([P(12, 16.5), P(15.5, 20), P(21.5, 13.5)]))
        p.end()


def file_icon(ext, t):
    color = Q(
        {
            "PDF": "#E25462",
            "DOC": "#3377DE",
            "XLS": "#139669",
            "PNG": "#9160DB",
            "ZIP": "#C68B24",
            "TXT": "#74879C",
            "DIR": "#4193FA",
            "CSV": "#069690",
        }[ext]
    )
    if t.dark:
        color = color.lighter(112)
    ico = G.QIcon()
    for d in (1, 2):
        pm = G.QPixmap(32 * d, 32 * d)
        pm.fill(Qt.GlobalColor.transparent)
        pm.setDevicePixelRatio(d)
        p = G.QPainter(pm)
        p.setRenderHint(AA)
        p.setPen(NO)
        if ext == "DIR":
            path = G.QPainterPath(P(2, 8))
            path.quadTo(2, 5, 5, 5)
            path.lineTo(12, 5)
            path.lineTo(15, 8)
            path.lineTo(27, 8)
            path.quadTo(30, 8, 30, 11)
            path.lineTo(30, 23)
            path.lineTo(2, 23)
            path.closeSubpath()
            p.fillPath(path, Q("#2773DD"))
            p.setBrush(Q("#BDE4FF"))
            p.drawRoundedRect(R(3, 10, 26, 14), 2, 2)
            p.setBrush(grad(0, 11, 0, 27, "#75C9FF", "#3691FA"))
            p.drawRoundedRect(R(1.5, 11.5, 29, 15.5), 2.8, 2.8)
        else:
            path = G.QPainterPath(P(7, 5))
            path.quadTo(7, 2, 10, 2)
            path.lineTo(20, 2)
            path.lineTo(27, 9)
            path.lineTo(27, 27)
            path.quadTo(27, 30, 24, 30)
            path.lineTo(10, 30)
            path.quadTo(7, 30, 7, 27)
            path.closeSubpath()
            fill = Q(mix(t["surface"], color, 0.12 if not t.dark else 0.24))
            p.fillPath(path, fill)
            p.setPen(G.QPen(Q(mix(color, t["surface"], 0.32)), 0.95))
            p.drawPath(path)
            p.setPen(NO)
            p.setBrush(color)
            p.drawPolygon(G.QPolygonF([P(20, 2), P(20, 9), P(27, 9)]))
            p.drawRoundedRect(R(3, 14, 23, 11), 2, 2)
            p.setPen(Q("white"))
            f = G.QFont("Segoe UI")
            f.setPixelSize(8)
            f.setBold(True)
            p.setFont(f)
            p.drawText(R(3, 13.4, 23, 11), A.AlignCenter, ext)
        p.end()
        ico.addPixmap(pm)
    return ico
