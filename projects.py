import json
from pathlib import Path
from core.paths import SAVE
def next_number():
 SAVE.mkdir(parents=True,exist_ok=True); a=[int(p.stem) for p in SAVE.glob('*.txt') if p.stem.isdigit()];return max(a,default=0)+1
def save(number,data,overwrite):
 t=str(number).strip()
 if not t.isdigit() or int(t)<1:raise ValueError('Номер договора должен быть положительным целым числом')
 SAVE.mkdir(parents=True,exist_ok=True);p=SAVE/f'{int(t)}.txt'
 if p.exists() and not overwrite(p):return None
 p.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');return p
def load(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
