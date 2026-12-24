import copy
TOLERANCE=1e-7

def number(p,name):
    try:value=float(p[name])
    except (KeyError,TypeError,ValueError) as e:raise ValueError(f'Некорректный параметр «{name}».') from e
    if value<=TOLERANCE:raise ValueError(f'Параметр «{name}» должен быть больше нуля.')
    return value

def create(data):
    if not isinstance(data,dict):raise ValueError('Параметры должны быть словарём.')
    shape=str(data.get('shape','')).lower();p={'shape':shape}
    for k,v in data.items():
        if k!='shape':p[k]=float(v)
    t=number(p,'thickness')
    if shape=='straight':
        w=number(p,'width');d=number(p,'depth');q=[(0,0),(w,0),(w,d),(0,d)]
    elif shape=='l_shape':
        r=number(p,'right');l=number(p,'left');dr=number(p,'depth_right');dl=number(p,'depth_left')
        if dl>=r or dr>=l:raise ValueError('Некорректные размеры Г-образной столешницы.')
        q=[(0,0),(r,0),(r,dr),(dl,dr),(dl,l),(0,l)]
    elif shape=='u_shape':
        c=number(p,'center');r=number(p,'right');l=number(p,'left');dc=number(p,'depth_center');dl=number(p,'depth_left');dr=number(p,'depth_right')
        if dl+dr>=c or dc>=l or dc>=r:raise ValueError('Некорректные размеры П-образной столешницы.')
        q=[(0,0),(c,0),(c,r),(c-dr,r),(c-dr,dc),(dl,dc),(dl,l),(0,l)]
    else:raise ValueError('Неизвестная форма.')
    return {'shape':shape,'parameters':p,'outline':q,'thickness':t,'operations':[],'cutouts':[]}

def region(i,name,o,u,v,w,d):
    x,y=o;ux,uy=u;vx,vy=v
    pts=[o,(x+ux*w,y+uy*w),(x+ux*w+vx*d,y+uy*w+vy*d),(x+vx*d,y+vy*d)]
    return {'id':i,'name':name,'origin':o,'u':u,'v':v,'width':w,'depth':d,'corners':pts}

def regions(m):
    if not m:return []
    p,s=m['parameters'],m['shape']
    if s=='straight':return [region('main','Столешница',(0,0),(1,0),(0,1),p['width'],p['depth'])]
    if s=='l_shape':return [region('center','Центральная часть',(0,0),(1,0),(0,1),p['right'],p['depth_right']),region('left','Левая часть',(0,p['depth_right']),(0,1),(1,0),p['left']-p['depth_right'],p['depth_left'])]
    return [region('center','Центральная часть',(0,0),(1,0),(0,1),p['center'],p['depth_center']),region('left','Левая часть',(0,p['depth_center']),(0,1),(1,0),p['left']-p['depth_center'],p['depth_left']),region('right','Правая часть',(p['center'],p['depth_center']),(0,1),(-1,0),p['right']-p['depth_center'],p['depth_right'])]

def dump(m):
    if not m:return None
    return {'parameters':copy.deepcopy(m['parameters']),'operations':copy.deepcopy(m.get('operations',[])),'cutouts':copy.deepcopy(m.get('cutouts',[]))}

def load(data):
    if not data:return None
    if 'parameters' not in data:raise ValueError('В проекте нет параметров столешницы.')
    m=create(data['parameters']);m['operations']=copy.deepcopy(data.get('operations',[]));m['cutouts']=copy.deepcopy(data.get('cutouts',[]));return m
