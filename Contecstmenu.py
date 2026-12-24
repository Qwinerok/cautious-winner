from PySide6.QtWidgets import QMenu
from ui.dialogs import countertop
def show_context_menu(viewport,pos):
 m=QMenu(viewport);a={m.addAction('Прямая столешница'):'straight',m.addAction('Г-образная столешница'):'l_shape',m.addAction('П-образная столешница'):'u_shape'};q=m.exec(pos)
 if q in a:
  data=countertop(viewport,a[q])
  if data:viewport.set_countertop(data)
