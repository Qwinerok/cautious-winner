import copy,math
from PySide6.QtCore import Qt,QPointF,QLineF,QRectF,Signal
from PySide6.QtGui import QColor,QFont,QImage,QLinearGradient,QPainter,QPen,QPolygonF
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import QInputDialog,QMenu,QMessageBox
from geometry.cad_body import build_body,edge_catalog,triangulate_shape
from models.countertop import create,dump,load,regions
from ui.dialogs import CutoutDialog

class Viewport3D(QOpenGLWidget):
    model_changed=Signal()
    def __init__(self,parent=None):
        super().__init__(parent);self.setObjectName('Viewport3D');self.setMouseTracking(True);self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.countertop=None;self.cad_shape=None;self.cad_edges=[];self.cad_triangles=[];self.geometry_error=None
        self.yaw=math.radians(-35);self.pitch=math.radians(-55);self.zoom=1.;self.pan_x=0.;self.pan_y=0.
        self.left=False;self.middle=False;self.left_dragged=False;self.last=QPointF();self.left_press=QPointF();self.pressed_edge=None;self.pressed_region=None
        self.mode='camera';self.hover_edge=None;self.hover_region=None;self.selected_edge=None
        self.material=QImage();self.material_tone=QColor('#c69a6b')
    def initializeGL(self):pass
    def resizeGL(self,w,h):self.update()
    def clear_selection(self):
        self.hover_edge=None;self.hover_region=None;self.selected_edge=None;self.pressed_edge=None;self.pressed_region=None
    def set_countertop(self,data):
        try:model=create(data)
        except Exception as e:QMessageBox.critical(self,'Столешница',str(e));return False
        old=self.countertop;self.countertop=model
        if not self.rebuild_geometry(True):self.countertop=old;self.rebuild_geometry(False);return False
        self.zoom=1.;self.pan_x=0.;self.pan_y=0.;self.clear_selection();self.model_changed.emit();return True
    def serialize_model(self):return dump(self.countertop)
    def load_model(self,data):
        try:model=load(data)
        except Exception as e:QMessageBox.critical(self,'Открытие проекта',str(e));return False
        old=self.countertop;self.countertop=model
        if model and not self.rebuild_geometry(True):self.countertop=old;self.rebuild_geometry(False);return False
        if not model:self.cad_shape=None;self.cad_edges=[];self.cad_triangles=[]
        self.clear_selection();self.update();self.model_changed.emit();return True
    def rebuild_geometry(self,show_error=False):
        if not self.countertop:self.cad_shape=None;self.cad_edges=[];self.cad_triangles=[];self.geometry_error=None;self.update();return True
        try:shape=build_body(self.countertop);edges=edge_catalog(shape,41);triangles=triangulate_shape(shape)
        except Exception as e:
            self.geometry_error=str(e)
            if show_error:QMessageBox.warning(self,'Геометрия',self.geometry_error)
            return False
        self.cad_shape=shape;self.cad_edges=edges;self.cad_triangles=triangles;self.geometry_error=None;self.clear_selection();self.update();return True
    def set_material(self,path):self.material=QImage(str(path));self.material_tone=self.calculate_material_tone();self.update()
    def calculate_material_tone(self):
        if self.material.isNull():return QColor('#c69a6b')
        w,h=self.material.width(),self.material.height();sx=max(1,w//16);sy=max(1,h//16);r=g=b=weight=0
        for y in range(sy//2,h,sy):
            for x in range(sx//2,w,sx):
                c=self.material.pixelColor(min(x,w-1),min(y,h-1));a=c.alpha()
                if a>8:r+=c.red()*a;g+=c.green()*a;b+=c.blue()*a;weight+=a
        return QColor(int(r/weight),int(g/weight),int(b/weight)) if weight else QColor('#c69a6b')
    def set_camera(self):self.mode='camera';self.clear_selection();self.update()
    def set_edge_mode(self,enabled=True):self.mode='edge' if enabled else 'camera';self.clear_selection();self.update()
    def set_select(self,enabled=True):self.mode='select' if enabled else 'camera';self.clear_selection();self.update()
    def center(self):
        if not self.countertop:return 0.,0.,0.
        q=self.countertop['outline'];t=float(self.countertop['thickness']);return (min(x for x,y in q)+max(x for x,y in q))/2,(min(y for x,y in q)+max(y for x,y in q))/2,-t/2
    def p3(self,p,z=None):
        cx,cy,cz=self.center();x,y,zv=p if z is None else (p[0],p[1],z);return float(x)-cx,float(y)-cy,float(zv)-cz
    def trans(self,p):
        x,y,z=p;cy=math.cos(self.yaw);sy=math.sin(self.yaw);x,y=cy*x-sy*y,sy*x+cy*y;cp=math.cos(self.pitch);sp=math.sin(self.pitch);return x,-(sp*y+cp*z),cp*y-sp*z
    def project(self,p):
        x,y,d=self.trans(p);return QPointF(self.width()/2+self.pan_x+x*self.zoom,self.height()/2+self.pan_y+y*self.zoom),d
    def project_world(self,p):return self.project(self.p3(p))
    def pp(self,p,z=0):return self.project(self.p3(p,z))[0]
    def normal_depth(self,n):
        x,y,z=n;ry=math.sin(self.yaw)*x+math.cos(self.yaw)*y;return math.cos(self.pitch)*ry-math.sin(self.pitch)*z
    def shade(self,n):
        light=(-.35,-.55,.76);dot=sum(n[i]*light[i] for i in range(3))/math.sqrt(sum(x*x for x in light));k=max(.55,min(1.18,.84+dot*.3));b=QColor(self.material_tone);return QColor(*(max(0,min(255,int(v*k))) for v in (b.red(),b.green(),b.blue())))
    def background_gradient(self):
        g=QLinearGradient(0,0,0,self.height());g.setColorAt(0,QColor('#6fa9dd'));g.setColorAt(1,QColor('#fbfdff'));return g
    def draw_model(self,painter):
        visible=[]
        for triangle in self.cad_triangles:
            if self.normal_depth(triangle['normal'])<=1e-8:continue
            projected=[self.project_world(p) for p in triangle['points']];visible.append((sum(x[1] for x in projected)/3,QPolygonF([x[0] for x in projected]),triangle['normal']))
        visible.sort(key=lambda x:x[0]);all_points=[p for _,poly,_ in visible for p in poly]
        rect=QRectF()
        if all_points:
            minx=min(p.x() for p in all_points);maxx=max(p.x() for p in all_points);miny=min(p.y() for p in all_points);maxy=max(p.y() for p in all_points);rect=QRectF(minx,miny,maxx-minx,maxy-miny)
        painter.save();painter.setPen(Qt.PenStyle.NoPen)
        for _,poly,n in visible:
            color=QColor(self.material_tone).darker(132) if n[2]<-.75 else self.shade(n);painter.setBrush(color);painter.drawPolygon(poly)
            if n[2]>.82 and not self.material.isNull() and not rect.isEmpty():
                painter.save();painter.setClipRegion(poly.toPolygon());painter.drawImage(rect,self.material);painter.restore()
        painter.restore()
    @staticmethod
    def segment_distance(p,a,b):
        dx=b.x()-a.x();dy=b.y()-a.y();l=dx*dx+dy*dy
        if l<=1e-12:return math.hypot(p.x()-a.x(),p.y()-a.y())
        t=max(0,min(1,((p.x()-a.x())*dx+(p.y()-a.y())*dy)/l));return math.hypot(p.x()-(a.x()+t*dx),p.y()-(a.y()+t*dy))
    def projected_edge(self,i):return [self.project_world(p) for p in self.cad_edges[i]['points']] if 0<=i<len(self.cad_edges) else []
    def find_edge(self,p):
        candidates=[]
        for i in range(len(self.cad_edges)):
            q=self.projected_edge(i)
            if len(q)<2:continue
            dist=min(self.segment_distance(p,q[j][0],q[j+1][0]) for j in range(len(q)-1))
            if dist<=9:candidates.append((dist,sum(x[1] for x in q)/len(q),i))
        if not candidates:return None
        near=min(x[0] for x in candidates);return max((x for x in candidates if x[0]<=near+1.5),key=lambda x:x[1])[2]
    def find_region(self,p):
        if not self.countertop:return None
        for r in reversed(regions(self.countertop)):
            if QPolygonF([self.pp(x) for x in r['corners']]).containsPoint(p,Qt.FillRule.OddEvenFill):return r
        return None
    def draw_edge(self,painter,i,color,width):
        q=self.projected_edge(i)
        if len(q)<2:return
        painter.save();painter.setPen(QPen(color,width,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
        for j in range(len(q)-1):painter.drawLine(QLineF(q[j][0],q[j+1][0]))
        painter.restore()
    def overlay(self,painter):
        if self.mode=='edge':
            if self.hover_edge is not None:self.draw_edge(painter,self.hover_edge,QColor('#fff3cf'),7)
            if self.selected_edge is not None:self.draw_edge(painter,self.selected_edge,QColor('#f5a623'),4.5)
        if self.mode=='select' and self.hover_region:
            painter.save();painter.setPen(QPen(QColor('#e8f4ff'),3));painter.setBrush(QColor(120,190,255,65));painter.drawPolygon(QPolygonF([self.pp(x) for x in self.hover_region['corners']]));painter.restore()
    def paintGL(self):
        painter=QPainter(self);painter.setRenderHint(QPainter.RenderHint.Antialiasing,True);painter.fillRect(self.rect(),self.background_gradient())
        if self.countertop and self.cad_triangles:self.draw_model(painter);self.overlay(painter)
        else:painter.setPen(QColor('#17345d'));painter.setFont(QFont('Segoe UI',15));painter.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,self.geometry_error or 'Создайте столешницу кнопкой слева')
        painter.end()
    def append_operation(self,operation):
        ops=self.countertop.setdefault('operations',[]);ops.append(operation)
        if self.rebuild_geometry(False):self.model_changed.emit();return
        ops.pop();error=self.geometry_error or 'Операция невозможна.';self.rebuild_geometry(False);QMessageBox.warning(self,'Кромка',error)
    def undo_last_operation(self):
        ops=self.countertop.get('operations',[])
        if ops:ops.pop();self.rebuild_geometry(True);self.model_changed.emit()
    def clear_operations(self):
        self.countertop.get('operations',[]).clear();self.rebuild_geometry(True);self.model_changed.emit()
    def open_edge_treatment_menu(self,i,pos):
        if i is None or not 0<=i<len(self.cad_edges):return
        menu=QMenu(self);z=menu.addAction('Z — фаска 45°…');menu.addSeparator();radii=[(menu.addAction(f'R{r}'),float(r)) for r in (3,6,9,12)];menu.addSeparator();undo=menu.addAction('Отменить последнюю обработку');clear=menu.addAction('Удалить все обработки');enabled=bool(self.countertop.get('operations'));undo.setEnabled(enabled);clear.setEnabled(enabled);selected=menu.exec(pos)
        if selected==undo:self.undo_last_operation();return
        if selected==clear:self.clear_operations();return
        signature=copy.deepcopy(self.cad_edges[i]['signature'])
        if selected==z:
            t=float(self.countertop['thickness']);maximum=max(.1,t*.95);size,ok=QInputDialog.getDouble(self,'Фаска 45°','Размер фаски, мм:',min(5.,maximum),.01,maximum,2)
            if ok:self.append_operation({'kind':'chamfer','size':size,'angle':45.,'edges':[signature]})
        for action,r in radii:
            if selected==action:self.append_operation({'kind':'fillet','radius':r,'edges':[signature]});return
    def cut_menu(self,region,pos):
        menu=QMenu(self);sink=menu.addAction('Мойка');hob=menu.addAction('Варочная панель');selected=menu.exec(pos)
        if selected not in (sink,hob):return
        dialog=CutoutDialog(self,'sink' if selected==sink else 'hob',region)
        if dialog.exec()!=dialog.DialogCode.Accepted:return
        value=dialog.data() if callable(dialog.data) else dialog.data;cuts=self.countertop.setdefault('cutouts',[]);cuts.append(copy.deepcopy(value))
        if not self.rebuild_geometry(False):cuts.pop();error=self.geometry_error;self.rebuild_geometry(False);QMessageBox.warning(self,'Вырез',error);return
        self.model_changed.emit()
    def mousePressEvent(self,e):
        self.setFocus();p=e.position();self.last=QPointF(p)
        if e.button()==Qt.MouseButton.MiddleButton:self.middle=True;e.accept();return
        if e.button()==Qt.MouseButton.LeftButton:
            self.left=True;self.left_dragged=False;self.left_press=QPointF(p);self.pressed_edge=self.find_edge(p) if self.mode=='edge' else None;self.pressed_region=self.find_region(p) if self.mode=='select' else None;self.selected_edge=self.pressed_edge;self.update();e.accept();return
        if e.button()==Qt.MouseButton.RightButton:
            if self.mode=='edge':self.open_edge_treatment_menu(self.find_edge(p),e.globalPosition().toPoint());e.accept();return
            if self.mode=='select':
                r=self.find_region(p)
                if r:self.cut_menu(r,e.globalPosition().toPoint())
                e.accept();return
        super().mousePressEvent(e)
    def mouseMoveEvent(self,e):
        p=e.position();dx=p.x()-self.last.x();dy=p.y()-self.last.y()
        if self.middle and e.buttons()&Qt.MouseButton.MiddleButton:self.pan_x+=dx;self.pan_y+=dy;self.last=QPointF(p);self.update();e.accept();return
        if self.left and e.buttons()&Qt.MouseButton.LeftButton:
            if math.hypot(p.x()-self.left_press.x(),p.y()-self.left_press.y())>=4:self.left_dragged=True
            if self.left_dragged:self.yaw+=math.radians(dx*.55);self.pitch=max(math.radians(-89),min(math.radians(89),self.pitch+math.radians(dy*.55)));self.last=QPointF(p);self.update();e.accept();return
        if self.mode=='edge':self.hover_edge=self.find_edge(p)
        elif self.mode=='select':self.hover_region=self.find_region(p)
        self.last=QPointF(p);self.update()
    def mouseReleaseEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:
            dragged=self.left_dragged;self.left=False;self.left_dragged=False
            if not dragged:
                if self.mode=='edge':self.open_edge_treatment_menu(self.find_edge(e.position()) if self.find_edge(e.position()) is not None else self.pressed_edge,e.globalPosition().toPoint())
                elif self.mode=='select':
                    r=self.find_region(e.position()) or self.pressed_region
                    if r:self.cut_menu(r,e.globalPosition().toPoint())
            self.pressed_edge=None;self.pressed_region=None;e.accept();return
        if e.button()==Qt.MouseButton.MiddleButton:self.middle=False;e.accept();return
        super().mouseReleaseEvent(e)
    def leaveEvent(self,e):
        if not self.left and not self.middle:self.hover_edge=None;self.hover_region=None;self.update()
        super().leaveEvent(e)
    def wheelEvent(self,e):
        old=self.zoom;new=max(.05,min(12.,old*1.15**(e.angleDelta().y()/120)));p=e.position();cx=self.width()/2;cy=self.height()/2;self.pan_x=p.x()-cx-(p.x()-cx-self.pan_x)*new/old;self.pan_y=p.y()-cy-(p.y()-cy-self.pan_y)*new/old;self.zoom=new;self.update();e.accept()
