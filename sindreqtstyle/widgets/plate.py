"""Gallery 的合成工件：按毫米作正投影，不依赖 VTK、GPU 或外部素材。"""

import math
from functools import lru_cache

from sindreqtstyle._qt import QtCore as C
from sindreqtstyle._qt import QtGui as G
from sindreqtstyle._qt import QtWidgets as W


def mix(a, b, factor):
    a, b = G.QColor(a), G.QColor(b)
    return G.QColor.fromRgbF(*(x + (y - x) * factor for x, y in zip(a.getRgbF(), b.getRgbF())))


@lru_cache(maxsize=8)
def contour(holes):
    """周期曲线构造夹具外轮廓；孔在每一个凸部的中心线上。"""
    angles = [i * math.tau / 144 for i in range(144)]
    return [(math.cos(a) * (35.5 + 2.5 * math.cos(holes*a)),
             math.sin(a) * (35.5 + 2.5 * math.cos(holes*a))) for a in angles]


class Drawing(W.QWidget):
    """浅色和深色工作台的一块有比例的材料样板，支持立体与正视、标注与孔型。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.dimensions = True
        self.holes = 6
        self.plan = False
        self.setAccessibleName("定位法兰：立体示意及正视工程图")
        self.setMinimumSize(210, 174)
        self.setSizePolicy(W.QSizePolicy.Policy.Expanding, W.QSizePolicy.Policy.Expanding)

    def set_view(self, plan):
        self.plan = bool(plan)
        self.update()

    def paintEvent(self, event):
        width, height = self.width(), self.height()
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        role = G.QPalette.ColorRole
        # 示意图采用独立的制图纸/暗色画板。系统的高对比文字仍由真实控件负责。
        dark = pal.color(role.Window).lightnessF() < .48
        paper = G.QColor("#232B32" if dark else "#E8EEF0")
        low = G.QColor("#1B2228" if dark else "#D7E0E2")
        ink = G.QColor("#C4CED3" if dark else "#435558")
        muted = G.QColor("#8B9AA2" if dark else "#52676A")
        measure = G.QColor("#9AD6CF" if dark else "#21685E")
        wash = G.QLinearGradient(0, 0, width*.80, height)
        wash.setColorAt(0, mix(paper, "white", .025 if dark else .32))
        wash.setColorAt(1, low)
        p.fillRect(self.rect(), wash)
        # 透视示意保留细网格作为空间参照；不逐像素绘制噪点，不使用持续重绘。
        grid = mix(paper, ink, .055 if dark else .085)
        p.setPen(G.QPen(grid, .65))
        for x in range(0, width, 28):
            p.drawLine(x, 0, x, height)
        for y in range(0, height, 28):
            p.drawLine(0, y, width, y)
        iso = not self.plan
        shrink = .60 if iso else 1.
        zoom = min((width-32) / (110 if width>340 else 87),
                   (height-32) / (64 if iso else 85))
        zoom = max(.4, zoom)
        cx, cy = width*.47, height*.52 + (4 if iso else 0)*zoom
        angle = -.38 if iso else -math.pi/2
        co, si = math.cos(angle), math.sin(angle)
        def project(x,y,z=0):
            return C.QPointF(cx+zoom*(x*co-y*si), cy+zoom*((x*si+y*co)*shrink - (z*.81 if iso else 0)))
        def ellipse(x,y,r,z):
            center = project(x,y,z)
            return C.QRectF(center.x()-r*zoom,center.y()-r*zoom*shrink,2*r*zoom,2*r*zoom*shrink)
        pts = contour(self.holes)
        def face(coords,z):
            pp = G.QPainterPath()
            pp.addPolygon(G.QPolygonF([project(x,y,z) for x,y in coords])); pp.closeSubpath()
            return pp
        def draw_solid(coords,z0,z1,base):
            top = face(coords,z1)
            if iso:
                # 连续墙先铺底色；可见面片由外法线与一个固定光源着色。
                base_side = C.QPointF(0,(z1-z0)*zoom*.81)
                shadow_face = top.translated(base_side)
                p.fillPath(shadow_face, G.QColor("#59666B"))
                for i,(x,y) in enumerate(coords):
                    u,v=coords[(i+1)%len(coords)]
                    a,b,c,d = project(x,y,z1),project(u,v,z1),project(u,v,z0),project(x,y,z0)
                    if b.x() >= a.x():
                        continue
                    dx,dy = u-x,v-y
                    nx,ny = dy, -dx
                    n = max(math.hypot(nx,ny), .001)
                    light = ((nx*co-ny*si)*-.8+(nx*si+ny*co)*.3)/n
                    tint = mix("#38454C","#D9E2E2",max(.08,min(.98,.45+.44*light)))
                    p.setPen(G.QPen(tint,.65)); p.setBrush(tint)
                    p.drawPolygon(G.QPolygonF([a,b,c,d]))
            bounds = top.boundingRect()
            grain = G.QLinearGradient(bounds.topLeft(), bounds.bottomRight())
            for at,c in ((0,"#B2C2C7"),(.21,"#F2F5F4"),(.41,base),(.69,"#A5B4B9"),(.86,"#DCE3E2"),(1,"#93A3A9")):
                grain.setColorAt(at,G.QColor(c))
            p.setPen(G.QPen(G.QColor("#E6ECEC"), .95)); p.setBrush(grain); p.drawPath(top)
            return top
        # 接触阴影只存在于示意画布，图线、应用窗口和 OpenGL 控件不使用图形特效。
        if iso:
            rect = ellipse(0,0,43,0).translated(4*zoom,4*zoom)
            p.save(); p.translate(rect.center()); p.scale(rect.width()/2,rect.height()/2)
            sh = G.QRadialGradient(0,0,1)
            for at,alpha in ((0,95),(.63,80),(.82,49),(1,0)):
                sh.setColorAt(at,G.QColor(9,22,26,alpha))
            p.setPen(C.Qt.PenStyle.NoPen);p.setBrush(sh);p.drawEllipse(C.QRectF(-1,-1,2,2));p.restore()
        else:
            p.setPen(G.QPen(muted,.7,C.Qt.PenStyle.DashDotLine))
            p.drawLine(project(-41,0),project(41,0));p.drawLine(project(0,-41),project(0,41))
        top_z = 9
        top = draw_solid(pts,0,top_z,"#C8D3D4")
        p.save(); p.setClipPath(top); p.setBrush(C.Qt.BrushStyle.NoBrush)
        for r in range(16,40):
            p.setPen(G.QPen(G.QColor(72,90,96,34 if r%3 else 61),.45))
            p.drawEllipse(ellipse(0,0,r+.3,top_z))
        p.restore()
        circles = [(0.,0.,12.,12.)]
        for i in range(self.holes):
            a = math.tau*i/self.holes
            circles.append((26*math.cos(a),26*math.sin(a),4.,top_z))
        boss = [(19*math.cos(i*math.tau/100),19*math.sin(i*math.tau/100)) for i in range(100)]
        draw_solid(boss,top_z,12,"#DBE3E3")
        p.setBrush(C.Qt.BrushStyle.NoBrush)
        for r in (14.,16.5,18.5):
            p.setPen(G.QPen(G.QColor(84,103,109,90),.65));p.drawEllipse(ellipse(0,0,r,12))
        # 镗孔：孔壁与远端通口裁在同一椭圆内，不拿实心深色斑替代通孔。
        for x,y,r,z in circles:
            mouth = ellipse(x,y,r,z)
            cut = G.QPainterPath();cut.addEllipse(mouth)
            wall = G.QLinearGradient(mouth.topLeft(),mouth.bottomRight())
            wall.setColorAt(0,G.QColor("#334047"));wall.setColorAt(.55,G.QColor("#65777C"));wall.setColorAt(1,G.QColor("#BDCACC"))
            p.save();p.setClipPath(cut);p.fillPath(cut,wall)
            p.setPen(C.Qt.PenStyle.NoPen);p.setBrush(low);p.drawEllipse(ellipse(x,y,r,0));p.restore()
            p.setBrush(C.Qt.BrushStyle.NoBrush);p.setPen(G.QPen(G.QColor("#5F7177"),.8));p.drawEllipse(mouth)
            p.setPen(G.QPen(G.QColor("#F2F5F1"),1));p.drawArc(mouth.adjusted(-.7,-.7,.7,.7),210*16,100*16)
        font = p.font(); font.setPointSizeF(8.2);font.setWeight(G.QFont.Weight.Medium)
        p.setFont(font)
        if self.dimensions and width>=330:
            # 选屏幕右侧的真实孔，而非固定的一条与所选孔型无关的装饰线。
            hole=max(circles[1:], key=lambda h: project(h[0],h[1],h[3]).x())
            a=project(hole[0],hole[1],hole[3])
            b=C.QPointF(min(width-82,a.x()+24),max(30,a.y()-24))
            c=C.QPointF(min(width-8,b.x()+64),b.y())
            p.setPen(G.QPen(measure,.9));p.drawLine(a,b);p.drawLine(b,c)
            p.setBrush(measure);p.drawEllipse(a,1.8,1.8)
            p.drawText(b+C.QPointF(2,-5),f"{self.holes} × Ø8")
        p.setPen(muted)
        p.drawText(C.QRectF(12,8,width-24,19),C.Qt.AlignmentFlag.AlignLeft,"AXON  /  XYZ" if iso else "FRONT  /  A–A")
        # 直尺长度由投影比例导出，不标虚假的固定图纸比例。
        if width>300:
            x,y=width-17,height-16
            dist=10*zoom
            p.setPen(G.QPen(muted,1))
            p.drawLine(C.QPointF(x-dist,y),C.QPointF(x,y))
            for end in (x-dist,x):
                p.drawLine(C.QPointF(end,y-2.5),C.QPointF(end,y+2.5))
            p.drawText(C.QRectF(x-dist-50,y-9,45,16), C.Qt.AlignmentFlag.AlignRight,"10 mm")
        p.end()
