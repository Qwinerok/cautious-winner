from PySide6.QtCore import QSize,Qt
from PySide6.QtGui import QFont,QIcon
from PySide6.QtWidgets import *
from core.paths import COUNTERTOP_ICON,EDGE_ICON
class SidePanel(QFrame):
 def __init__(self):
  super().__init__();self.setObjectName('SidePanel');self.setFixedWidth(62);v=QVBoxLayout(self);v.setContentsMargins(8,8,8,8)
  self.countertop_button=self.make('',False,'Создать столешницу',COUNTERTOP_ICON);self.select_button=self.make('V',True,'Выбор области');self.edge_button=self.make('',True,'Скругление кромки',EDGE_ICON);self.settings_button=self.make('⚙',False,'Настройки')
  for x in (self.countertop_button,self.select_button,self.edge_button,self.settings_button):v.addWidget(x)
  v.addStretch()
 def make(self,text,check,tip,icon=None):
  b=QToolButton();b.setText(text);b.setCheckable(check);b.setToolTip(tip);b.setFixedSize(44,44);b.setFont(QFont('Segoe UI',17,QFont.Weight.Bold))
  if icon and icon.exists():b.setIcon(QIcon(str(icon)));b.setIconSize(QSize(38,38))
  return b
class TopPanel(QFrame):
 def __init__(self):
  super().__init__();self.setObjectName('TopPanel');self.setFixedHeight(76);h=QHBoxLayout(self);h.setContentsMargins(8,5,8,5)
  self.save_button=self.make('Сохранить');self.open_button=self.make('Открыть');self.estimate_button=self.make('Смета');self.cutting_button=self.make('Раскрой');self.documents_button=self.make('Документы ИП');self.database_button=self.make('База');self.database_button.setCheckable(True)
  for x in (self.save_button,self.open_button,self.estimate_button,self.cutting_button,self.documents_button,self.database_button):h.addWidget(x)
  box=QWidget();v=QVBoxLayout(box);v.setContentsMargins(0,0,0,0);v.setSpacing(1);self.material_button=self.make('Выберите материал');self.material_label=QLabel('Материал не выбран');self.material_label.setObjectName('MaterialStatus');self.material_label.setAlignment(Qt.AlignmentFlag.AlignCenter);self.material_label.setMaximumWidth(230);v.addWidget(self.material_button);v.addWidget(self.material_label);h.addWidget(box)
  h.addStretch();h.addWidget(QLabel('№ договора:'));self.contract_edit=QLineEdit();self.contract_edit.setPlaceholderText('Введите номер');self.contract_edit.setMaximumWidth(160);h.addWidget(self.contract_edit)
 @staticmethod
 def make(t):b=QPushButton(t);b.setObjectName('MenuButton');return b
