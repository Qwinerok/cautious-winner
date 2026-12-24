from PySide6.QtWidgets import *
FORMS={'straight':('Прямая',[('width','Ширина',1000),('depth','Глубина',600),('thickness','Толщина',40)]),'l_shape':('Г-образная',[('left','Слева',1200),('right','Справа',1800),('depth_left','Глубина слева',600),('depth_right','Глубина справа',600),('thickness','Толщина',40)]),'u_shape':('П-образная',[('left','Слева',1600),('center','По центру',2200),('right','Справа',1600),('depth_left','Глубина слева',600),('depth_center','Глубина центра',600),('depth_right','Глубина справа',600),('thickness','Толщина',40)])}
def countertop(parent,shape):
 d=QDialog(parent);d.setWindowTitle(FORMS[shape][0]);f=QFormLayout();fields={}
 for key,label,value in FORMS[shape][1]:
  x=QSpinBox();x.setRange(1,100000);x.setValue(value);x.setSuffix(' px');fields[key]=x;f.addRow(label+':',x)
 b=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);ok=b.button(QDialogButtonBox.StandardButton.Ok);ok.setDefault(True);ok.setAutoDefault(True);b.accepted.connect(d.accept);b.rejected.connect(d.reject)
 v=QVBoxLayout(d);v.addLayout(f);v.addWidget(b)
 if d.exec()!=QDialog.DialogCode.Accepted:return None
 return {'shape':shape,**{k:x.value() for k,x in fields.items()}}
class CutoutDialog(QDialog):
 def __init__(self,parent,kind,r):
  super().__init__(parent);self.kind=kind;self.r=r;self.setWindowTitle('Мойка' if kind=='sink' else 'Варочная панель');f=QFormLayout()
  self.w=self.spin(400 if kind=='sink' else 560);self.d=self.spin(400 if kind=='sink' else 490);f.addRow('Ширина:',self.w);f.addRow('Глубина:',self.d);self.rad=None
  if kind=='sink':self.rad=self.spin(10);f.addRow('Радиус:',self.rad)
  self.left=QLineEdit();self.right=QLineEdit();self.bottom=self.spin(80 if kind=='sink' else 65);f.addRow('Отступ слева:',self.left);f.addRow('Отступ справа:',self.right);f.addRow('Отступ снизу:',self.bottom)
  b=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);b.button(QDialogButtonBox.StandardButton.Ok).setDefault(True);b.accepted.connect(self.check);b.rejected.connect(self.reject)
  v=QVBoxLayout(self);v.addWidget(QLabel(f"Область: {r['name']} — {r['width']:g} × {r['depth']:g} px"));v.addLayout(f);v.addWidget(b)
 @staticmethod
 def spin(n):x=QSpinBox();x.setRange(0,100000);x.setValue(n);x.setSuffix(' px');return x
 def optional(self,x):
  t=x.text().strip()
  if not t:return None
  if not t.isdigit():raise ValueError('Отступ должен быть целым числом')
  return int(t)
 def check(self):
  try:
   l,r=self.optional(self.left),self.optional(self.right)
   if (l is None)==(r is None):raise ValueError('Заполните ровно один отступ: слева или справа')
   W,D,b=self.w.value(),self.d.value(),self.bottom.value();x=l if l is not None else self.r['width']-r-W
   if W<=0 or D<=0 or x<0 or x+W>self.r['width'] or b+D>self.r['depth']:raise ValueError('Вырез не помещается в выбранной области')
   o,u,v=self.r['origin'],self.r['u'],self.r['v'];origin=[o[0]+u[0]*x+v[0]*b,o[1]+u[1]*x+v[1]*b]
   self.data={'kind':self.kind,'region':self.r['id'],'origin':origin,'u':list(u),'v':list(v),'width':W,'depth':D,'radius':self.rad.value() if self.rad else 0};self.accept()
  except ValueError as e:QMessageBox.warning(self,'Проверьте размеры',str(e))
