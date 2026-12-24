from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QDialogButtonBox,QDoubleSpinBox,QFormLayout,QLabel,QMessageBox,QPushButton,QVBoxLayout
class RadiusDialog(QDialog):
 def __init__(self,parent,thickness,current=3.0):
  super().__init__(parent);self.setWindowTitle("Скругление кромки");self.setModal(True)
  self.radius=QDoubleSpinBox(self);self.radius.setDecimals(1);self.radius.setSingleStep(.5);self.radius.setRange(.1,max(.1,float(thickness)));self.radius.setValue(min(max(.1,float(current)),float(thickness)));self.radius.setSuffix(" мм");self.radius.selectAll()
  f=QFormLayout();f.addRow("Задайте радиус:",self.radius);hint=QLabel(f"Максимальный радиус: {thickness:g} мм");hint.setStyleSheet("color:#596a7d")
  box=QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel);ok=QPushButton("Подтвердить");ok.setDefault(True);box.addButton(ok,QDialogButtonBox.ButtonRole.AcceptRole);ok.clicked.connect(self.accept);box.rejected.connect(self.reject)
  v=QVBoxLayout(self);v.addLayout(f);v.addWidget(hint);v.addWidget(box,0,Qt.AlignmentFlag.AlignHCenter)
def ask_radius(parent,thickness,current=3.0):
 if float(thickness)<=0:return None
 d=RadiusDialog(parent,float(thickness),current)
 return float(d.radius.value()) if d.exec()==QDialog.DialogCode.Accepted else None
def treatment_radius(value):
 if isinstance(value,dict):return float(value.get('radius',0))
 if isinstance(value,(int,float)):return float(value)
 s=str(value or '').upper().strip()
 try:return float(s[1:]) if s.startswith('R') else 0
 except ValueError:return 0
