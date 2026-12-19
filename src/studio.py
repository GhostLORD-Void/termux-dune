"""Dune • a native 24-bit terminal landscape & mobile shell palette."""
import os, sys, time, math, shutil, select, tty, termios, tempfile, subprocess, unicodedata, re
from pathlib import Path
BASE = Path(__file__).resolve().parent
HOME = Path.home()
STYLE = HOME/'.termux/colors.properties'
QUIET = BASE/'compact'
ESC = '\033['
RESET = ESC+'0m'
PALETTES = {
    # canvas, text, cursor, ANSI 0..15
    'ember': '171310 FFEAD3 FFB85A 29211E FF8171 B6D18C FFC36A 96BCDE E7A5B0 7AD2BB E8D9C9 BAA493 FF957A D6EBA6 FFDC91 B6D9FD F8B7C8 A6E7CD FFF6E7',
    'oasis': '081D1A E1F3DE A2F1BC 12342D FF9782 88DAB2 FAD17C 9DBFCE E6A8BC 57D6CA CEE2D6 90B4A5 FFB197 A5F7C2 FFE292 B7D6EB EBBAD4 94E9DD F7FFEC',
    'linen': 'FFF4DD 33241B 99422A 40322C AE3222 3C632F 93510B 315F88 854D75 116A60 665042 7C614D 9E301E 366334 844504 234B76 74325D 085953 271E17',
}
SCENES = {
    # zenith, low sky, horizon, sun, mesas, back dune, crest, front dune, silhouette, sky type
    'ember':'442335 B74138 FFAB52 FFF1A7 993935 CA522F EE7835 752E25 27161C FFF1D5',
    'oasis':'08262D 126158 87C39A FFF7D1 2D7160 268174 52AF85 12534C 082623 E1FFDB',
    'linen':'FFE2A7 FFA969 F99056 FFFADB D66643 AD4833 FEC276 873B2E 482C2A 522F21',
}
def active():
    try:
        key = STYLE.read_text().splitlines()[0].split()[-1]
        if key in PALETTES: return key
    except (OSError, IndexError): pass
    return 'ember'

def config(key):
    names = ['background','foreground','cursor'] + ['color%d'%n for n in range(16)]
    return '# DUNE '+key+'\n'+''.join(f'{k}=#{v}\n' for k,v in zip(names,PALETTES[key].split(),strict=True))

def atomic(dst,data):
    f=tempfile.NamedTemporaryFile(dir=dst.parent,delete=False)
    try:
        with f: f.write(data)
        os.replace(f.name,dst)
    finally:
        Path(f.name).unlink(missing_ok=True)

def change(key):
    if STYLE.is_symlink() or not (BASE/'active').is_file():
        raise OSError('DUNE is inactive or colors.properties is linked')
    old=STYLE.read_bytes()
    atomic(STYLE,config(key).encode())
    try: subprocess.run(['termux-reload-settings'],check=True,timeout=10,stdout=subprocess.DEVNULL)
    except (OSError,subprocess.SubprocessError):
        atomic(STYLE,old)
        raise OSError('Could not apply colors')

def clean(s):
    return ''.join(c if c.isprintable() else '?' for c in str(s))

def width(s):
    return sum(0 if unicodedata.combining(c) else 1+(unicodedata.east_asian_width(c) in 'WF') for c in s)

def fit(s,n):
    if n<=0: return ''
    if width(s)<=n: return s
    out=''
    for c in s:
        if width(out+c)>=n: break
        out+=c
    return out+'…'

def pair(a,b,w):
    b=fit(b,w//2)
    a=fit(a,w-width(b)-1)
    return a+' '*(w-width(a)-width(b))+b

def rgb(x): return tuple(bytes.fromhex(x))
def mix(a,b,t):
    return tuple(round(x+(y-x)*max(0,min(1,t))) for x,y in zip(a,b))

def art(w,rows,theme,phase=0):
    """Half-cell pixel art. Keep the solar disc round at phone widths."""
    night=theme=='oasis'
    z,lo,hz,sun,cliff,sand,rim,shadow,ink,title=map(rgb,SCENES[theme].split())
    h=2*rows
    cx,cy=int(.70*w),int(.47*h)
    r=max(1.8,min(w*.117,h*.236))
    grid=[]
    for y in range(h):
        v=y/(h-1)
        sky=mix(z,lo,v/.34) if v<.34 else mix(lo,hz,(v-.34)/.29)
        row=[]
        for x in range(w):
            u=x/w
            dist=math.hypot((x-cx)*.93,y-cy)
            c=mix(sky,sun,.32*max(0,1-dist/(r*2.25))**2)
            if dist<r+.5:
                fraction=min(1,r+.5-dist)
                if night: fraction*=min(1,max(0,math.hypot((x-cx)-.45*r,(y-cy)+.38*r)-r*.9+.5))
                c=mix(c,mix(sun,hz,0 if night else max(0,y-cy)*.09),fraction)
            elif v<.36 and y>1 and (x*17+y*23)%47==3:
                c=mix(sky,sun,(.68 if (x+phase)%3==0 else .36) if night else .14)
            if .31<v<.55 and dist>r+1 and .25<u<.47 and y==h//3:
                c=mix(c,hz,.22)
            # Sandstone towers and a low pass under the sun.
            level=.64-.09*math.sin(8*u+.9)-.035*math.sin(33*u)
            if .02<u<.18: level-=.12
            if .07<u<.16: level-=.08
            if .29<u<.34: level-=.13
            if .86<u<.90 or u>.93: level-=.12
            if v>=level: c=cliff
            crest=.69+.075*math.sin(7*u-2.6)+.019*math.sin(18*u)
            if v>=crest: c=rim if (v-crest)*h<.88 else sand
            if v>=.79+.105*math.sin(8*u-.9): c=shadow
            if v>=.91-.095*math.cos(8*u-1): c=ink
            row.append(c)
        grid.append(row)
    # Foreground saguaro.
    if w>=25 and h>=10:
        x=int(.215*w); base=int(.87*h); top=base-max(4,round(.39*h))
        for y in range(top,base+1): grid[y][x]=ink
        for s,dy in ((-1,2),(1,3)):
            y=top+dy
            grid[y][x+s]=grid[y][x+2*s]=grid[y-1][x+2*s]=ink
            if h>=14 and s>0: grid[y-2][x+2*s]=ink
    lines=[]
    stamp=time.strftime('%H:%M')
    head=pair('D U N E' if w>18 else 'DUNE',stamp,w-4)
    grid[0]=grid[1]=[z]*w
    def fmt(c): return '%d;%d;%d'%c
    lines.append(ESC+'48;2;'+fmt(z)+';38;2;'+fmt(title)+';1m  '+head+'  '+RESET)
    for y in range(2,h,2):
        line=''; last=None
        for a,b in zip(grid[y],grid[y+1]):
            if (a,b)!=last:
                line+=ESC+'38;2;'+fmt(a)+';48;2;'+fmt(b)+'m'
                last=(a,b)
            line+='▀' if a!=b else ' '
        lines.append(line+RESET)
    return lines

def color(n,s,bold=False):
    return ESC+('1;' if bold else '')+str(n)+'m'+s+RESET

def metrics():
    out=[]
    try:
        d={}
        with open('/proc/meminfo') as f:
            for row in f:
                k,v,*_=row.split()
                if k in ('MemTotal:','MemAvailable:'): d[k]=int(v)*1024
        out.append(('RAM',d['MemAvailable:'],d['MemTotal:']))
    except (OSError,ValueError,KeyError): pass
    try:
        t,u,f=shutil.disk_usage(HOME)
        out.append(('Disk',f,t))
    except OSError: pass
    return out

def meters(w):
    lines=[]
    for name,free,total in metrics():
        if not total: continue
        p=round(100*(total-free)/total)
        value=f'{p:>3}%'
        if w>=31: value+=f'  {free/2**30:.1f}G free'
        size=max(2,w-7-len(value))
        n=round(size*p/100)
        lines.append(color(39,name.ljust(5))+color(91 if p>89 else 93 if name=='RAM' else 96,'━'*n)+color(90,'┄'*(size-n))+color(39,'  '+value))
    return lines

def welcome(key,w,h):
    if w<16: return [color(93,'DUNE'[:w])]
    if h<11 or QUIET.exists():
        return [' '+color(93,'DUNE',True)+color(90,'  /  '+time.strftime('%H:%M'))]
    rows=min(9,max(5,h//3),max(5,(w+3)//5))
    hint='dune-ui → menu' if w>=32 else 'dune-ui'
    return art(w,rows,key)+[' '+color(90,pair(time.strftime('%a  %d %b'),hint,w-2)),'']

def keypress():
    if not select.select([0],[],[],2)[0]: return 'tick'
    def byte(wait=.08):
        if not select.select([0],[],[],wait)[0]: return b''
        b=os.read(0,1)
        if not b: raise EOFError
        return b
    k=byte()
    if k in (b'\x03',b'\x04',b'q',b'Q'): return 'quit'
    if k in (b'\r',b'\n',b' '): return 'open'
    if k in (b'\x08',b'\x7f'): return 'back'
    if k!=b'\x1b': return k.decode('ascii','ignore')
    mode=byte()
    if mode not in (b'[',b'O'): return 'back'
    s=byte()
    if s==b'M': # X10
        code,x,y=(byte() for _ in range(3))
        if not code or not x or not y: return ''
        b=code[0]-32
        return {64:'up',65:'down',0:(x[0]-32,y[0]-32)}.get(b,'')
    while s and s[-1]<64 and len(s)<40:
        more=byte()
        if not more: break
        s+=more
    if s.startswith(b'<'):
        m=re.fullmatch(rb'<(\d+);(\d+);(\d+)M',s)
        if not m: return ''
        b,x,y=map(int,m.groups())
        return {64:'up',65:'down',0:(x,y)}.get(b,'')
    return {b'A':'up',b'B':'down',b'C':'open',b'D':'back',b'5~':'pgup',
            b'6~':'pgdn',b'24~':'quit',b'H':'first',b'F':'last'}.get(s,'')

def displaypath(p):
    if p==HOME: return '~'
    if p.is_relative_to(HOME): return clean('~/'+str(p.relative_to(HOME)))
    return clean(p)

def prop(name):
    try: return clean(subprocess.check_output(['/system/bin/getprop',name],timeout=1,stderr=subprocess.DEVNULL).decode().strip())
    except (OSError,ValueError,subprocess.SubprocessError): return ''

class Panel:
    def __init__(self):
        self.key=active()
        self.page='home'
        self.pos=0
        self.dir=Path.cwd()
        self.hidden=False
        self.notice=''
        self.node=''
        self.osver=''
        self.rows=[]
        self.load()
    def load(self):
        self.notice=''
        if self.page=='home':
            self.rows=[
                ('Folders','~' if self.dir==HOME else clean(self.dir.name or '/'),'files'),
                ('System','Live','stats'),
                ('Palette',self.key.title(),'colors'),
                ('Startup','Compact' if QUIET.exists() else 'Scenic','toggle'),
                ('Key guide','Swipe ↑','guide'),
                ('Shell','Quit','quit')]
        elif self.page=='colors':
            self.rows=[(name.title(),('● ' if name==self.key else '')+label,name)
                       for name,label in zip(PALETTES,['Sunset','Moon','Light'])]
            self.rows.append(('Back','','home'))
        elif self.page=='files':
            self.rows=[('Use this folder','cd','use'),('Parent','..','parent')]
            seen={self.dir}
            for name,p in (('Home',HOME),('Downloads',HOME/'storage/downloads'),('Shared',HOME/'storage/shared')):
                if p not in seen and p.is_dir():
                    self.rows.append((name,'Jump',p)); seen.add(p)
            self.rows.append(('Hidden folders','On' if self.hidden else 'Off','hidden'))
            try:
                with os.scandir(self.dir) as items:
                    children=[]
                    for item in items:
                        if not self.hidden and item.name.startswith('.'): continue
                        try:
                            if item.is_dir() and Path(item.path) not in seen:
                                children.append((clean(item.name),'›',Path(item.path)))
                        except OSError: pass
                self.rows.extend(sorted(children,key=lambda x:x[0].casefold()))
            except OSError: self.notice='Folder not readable'
        else:
            self.rows=[('Back','','home')]
            if self.page=='stats':
                self.node=prop('ro.product.model')
                self.osver=prop('ro.build.version.release')
        self.pos=min(self.pos,len(self.rows)-1)
    def draw(self):
        cols,h=shutil.get_terminal_size()
        w=min(cols-1,68); left=max(1,1+(cols-w)//2)
        buf=[ESC+'H'+ESC+'2J']
        self.targets={}
        self.span=1
        def drawat(y,s):
            if 1<=y<=h: buf.append(f'{ESC}{y};{left}H'+s+RESET)
        def flush():
            sys.stdout.write(''.join(buf)); sys.stdout.flush()
        if w<18 or h<7:
            drawat(1,fit('Resize / q exits',max(1,w)))
            flush(); return
        cur=self.rows[self.pos][2]
        key=cur if self.page=='colors' and cur in PALETTES else self.key
        y=1
        nh=min(10,(w+3)//5,h-11)
        if self.page in ('home','colors') and nh>=5:
            for s in art(w,nh,key,int(time.time()/2)):
                drawat(y,s); y+=1
            if h>21: y+=1
        title={'home':'Launch','stats':'System','colors':'Palette','guide':'Keys','files':'Folders'}[self.page]
        path=displaypath(self.dir)
        if width(path)>(w-2)//2: path='…/'+clean(self.dir.name)
        name={'home':time.strftime('%a %d %b'),'files':path,
              'colors':'Preview','stats':time.strftime('%H:%M:%S'),'guide':'Swipe up'}[self.page]
        if self.page!='home':
            self.targets[y]='back'
            title='‹ '+title
        drawat(y,' '+color(93,pair(title,name,w-2),True)); y+=1
        if self.page in ('home','colors') and h-y>2*len(self.rows): y+=1
        if self.page in ('stats','guide'):
            if self.page=='stats':
                details=meters(w-2)+['',color(96,'Device   ')+fit(self.node or os.uname().machine,w-11),
                    color(96,'OS       ')+fit('Android '+self.osver,w-11),
                    color(96,'CPU      ')+fit(os.uname().machine,w-11),
                    color(96,'Kernel   ')+fit(clean(os.uname().release),w-11),
                    color(96,'Python   ')+sys.version.split()[0]]
            else:
                details=[color(96,fit(k.ljust(9),9))+fit(v,w-11) for k,v in [
                    ('DUNE','Open / close'),('DUNE ↑','History search'),('ESC ↑','Clear screen'),
                    ('← / → ↑','Home / End'),('↑ / ↓ ↑','Page up / down'),
                    ('/ - | . ↑','~  _  &  ..'),('Ctrl+R','History search'),('dune art','Landscape'),
                    ('dune info','System stats'),('dune help','All commands')]]
            if h>=len(details)+8: y+=1
            for s in details:
                if y>=h-2: break
                drawat(y,' '+s); y+=1
            if y<h-3: y+=1
        avail=max(1,h-y)
        step=2 if avail>=2*len(self.rows) or (self.page=='files' and avail>=20) else 1
        self.span=max(1,avail//step)
        start=max(0,min(len(self.rows)-self.span,self.pos-self.span//2))
        for i in range(start,min(start+self.span,len(self.rows))):
            label,value,action=self.rows[i]
            line=pair(label,value,w-6)
            if i==self.pos:
                s=ESC+'7;93;1m'+'  › '+line+'  '+RESET
            else: s=color(90,'  · ')+line
            drawat(y,s)
            for j in range(step): self.targets[y+j]=i
            y+=step
        if self.page=='home' and h-y>=4:
            for j,bar in enumerate(meters(w-2)): drawat(y+1+j,' '+bar)
        tip='↑↓ Move   Enter Select   q Exit' if self.page=='home' else '← Back   Enter Select   q Exit'
        if w<34: tip='↑↓  Enter  q' if self.page=='home' else '←  Enter  q'
        if self.page=='files': tip=f'{self.pos+1}/{len(self.rows)}   ← Back   q Exit'
        drawat(h,' '+color(91 if self.notice else 90,fit(self.notice or tip,w-2)))
        self.targets[h]='quit' if self.page=='home' else 'back'
        flush()
    def navigate(self,page):
        self.page=page
        self.pos=list(PALETTES).index(self.key) if page=='colors' else 0
        self.load()
    def run(self):
        while True:
            self.draw()
            k=keypress()
            if k=='tick': continue
            if isinstance(k,tuple):
                hit=self.targets.get(k[1])
                if hit is None: continue
                if isinstance(hit,int): self.pos=hit; k='open'
                else: k=hit
            if k=='quit': return
            if k=='back':
                if self.page=='home': return
                self.navigate('home'); continue
            if k in ('up','k'): self.pos=(self.pos-1)%len(self.rows)
            elif k in ('down','j','\t'): self.pos=(self.pos+1)%len(self.rows)
            elif k=='pgup': self.pos=max(0,self.pos-self.span)
            elif k=='pgdn': self.pos=min(len(self.rows)-1,self.pos+self.span)
            elif k=='first': self.pos=0
            elif k=='last': self.pos=len(self.rows)-1
            elif k=='open':
                a=self.rows[self.pos][2]
                try:
                    if a=='quit': return
                    if a=='use':
                        os.write(3,os.fsencode(self.dir)+b'.'); return
                    if a=='parent' or isinstance(a,Path):
                        path=self.dir.parent if a=='parent' else a
                        path=path.resolve(strict=True)
                        if not os.access(path,os.R_OK|os.X_OK): raise OSError('Access denied')
                        self.dir=path; self.pos=0; self.load()
                    elif a=='hidden': self.hidden=not self.hidden; self.load()
                    elif a=='toggle':
                        if QUIET.exists(): QUIET.unlink()
                        else: QUIET.touch()
                        self.load()
                    elif a in PALETTES:
                        if a!=self.key: change(a); self.key=a
                        self.navigate('home')
                    else: self.navigate(a)
                except (OSError,RuntimeError) as e: self.notice=clean(e)

def openpanel():
    if not (os.isatty(0) and os.isatty(1)):
        print('Open dune in an interactive terminal.'); return
    saved=termios.tcgetattr(0)
    try:
        tty.setraw(0)
        print(ESC+'?1049h'+ESC+'?25l'+ESC+'?1000h'+ESC+'?1006h',end='',flush=True)
        Panel().run()
    finally:
        termios.tcsetattr(0,termios.TCSADRAIN,saved)
        print(ESC+'?1006l'+ESC+'?1000l'+ESC+'?25h'+RESET+ESC+'?1049l',end='',flush=True)

def main(args):
    key=active()
    cols,h=shutil.get_terminal_size()
    w=max(1,min(cols-1,68))
    cmd=args[0] if args else 'help'
    if cmd=='panel': openpanel()
    elif cmd=='welcome': print('\n'.join(welcome(key,w,h)))
    elif cmd=='art':
        if w>=16: print('\n'.join(art(w,min(12,max(5,w//5)),key)))
        else: print('DUNE')
    elif cmd=='info': print('\n'.join(meters(max(w,16))))
    elif cmd in ('scenic','compact'):
        if cmd=='compact': QUIET.touch()
        else: QUIET.unlink(missing_ok=True)
        print('Startup · '+cmd.title())
    elif cmd=='theme' and len(args)==2 and args[1] in PALETTES:
        change(args[1]); print('Palette · '+args[1].title())
    else:
        print(color(93,'D U N E',True)+'   /   '+key.title())
        print('dune-ui      Open menu (F12)\ndune-ui art  Show landscape\ndune-ui info Memory and disk\ndune-ui theme ember | oasis | linen\ndune-ui compact / dune-ui scenic\ndune-ui restore   Restore backup')
        if cmd not in ('help','--help','-h'): return 2

if __name__=='__main__':
    try: sys.exit(main(sys.argv[1:]))
    except (KeyboardInterrupt,EOFError): pass
    except OSError as err: sys.exit('Dune · '+clean(err))
