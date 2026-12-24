from PySide6.QtWidgets import QFrame,QLabel,QVBoxLayout
from geometry.tools import edge_length
def treatment_name(value):
    """Возвращает строковое название обработки."""

    if value is None:
        return None

    if isinstance(value, str):
        value = value.strip()
        return value or None

    if isinstance(value, dict):
        # Сначала ищем поле с отображаемым названием.
        for key in (
            "name",
            "title",
            "label",
            "treatment",
            "profile",
            "edge_type",
            "type",
            "kind",
            "id",
        ):
            candidate = value.get(key)

            if candidate is None:
                continue

            result = treatment_name(candidate)

            if result:
                return result

        # Совместимость с неизвестной структурой словаря.
        parts = []

        for key in sorted(value, key=str):
            result = treatment_name(value[key])

            if result:
                parts.append(f"{key}: {result}")

        return ", ".join(parts) or None

    if isinstance(value, (list, tuple, set)):
        parts = []

        for item in value:
            result = treatment_name(item)

            if result:
                parts.append(result)

        return ", ".join(parts) or None

    return str(value)
class BaseView(QFrame):
 def __init__(self):
  super().__init__();self.setObjectName('BaseView');v=QVBoxLayout(self);v.setContentsMargins(30,24,30,24);title=QLabel('Распил');title.setObjectName('BaseTitle');v.addWidget(title);self.labels=[]
  for text in ['Столешница не создана','Периметр: 0 px','Толщина: 0 px','Кромка: не выбрана','Вырезы: отсутствуют']:
   x=QLabel(text);x.setWordWrap(True);x.setObjectName('BaseInformation');v.addWidget(x);self.labels.append(x)
  v.addStretch()
 def update_from_viewport(self,v):
  m=v.countertop
  if not m:return
  names={'straight':'Прямая','l_shape':'Г-образная','u_shape':'П-образная'};q=m['outline'];per=sum(edge_length(q,i) for i in range(len(q)));tot={}
  for i, treatment in (m.get("treatments") or {}).items():
    name = treatment_name(treatment)

    if not name:
        continue

    try:
        edge_index = int(i)
    except (TypeError, ValueError):
        continue

    length = edge_length(q, edge_index)
    tot[name] = tot.get(name, 0) + length
  edge='; '.join(f'{k} — {n:.2f} px' for k,n in sorted(tot.items())) or 'не выбрана';cuts=', '.join('мойка' if c['kind']=='sink' else 'варочная панель' for c in m['cutouts']) or 'отсутствуют'
  for x,t in zip(self.labels,[f"Форма: {names[m['shape']]}",f'Периметр: {per:.2f} px',f"Толщина: {m['thickness']:g} px",f'Кромка: {edge}',f'Вырезы: {cuts}']):x.setText(t)
