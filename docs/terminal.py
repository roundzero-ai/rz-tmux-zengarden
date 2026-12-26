"""The key page of the terminal as a web page, for images.sh: terminal.py COLUMNS FILE"""
import subprocess,re,html,os,pty,struct,fcntl,termios,sys
w=int(sys.argv[1]); pid,fd=pty.fork()
if pid==0: os.execvp('bash',['bash','-c',f'stty cols {w} rows 45; exec bash ../scripts/zen.sh keys'])
import time,threading; out=b''
def rd():
    global out
    while True:
        try: d=os.read(fd,9999)
        except OSError: return
        if not d: return
        out+=d
threading.Thread(target=rd,daemon=True).start(); time.sleep(1.5); os.write(fd,b' '); time.sleep(.3)
def col(n):
    n=int(n)
    if n>231: v=8+(n-232)*10; return f'rgb({v},{v},{v})'
    n-=16; f=lambda x:0 if x==0 else 55+40*x; return f'rgb({f(n//36)},{f(n//6%6)},{f(n%6)})'
st={}; res=''
for part in re.split(r'(\x1b\[[0-9;]*m)',out.decode().replace('\r','')):
    m=re.match(r'\x1b\[([0-9;]*)m',part)
    if m:
        c=m[1]
        if c in('','0'): st={}
        elif c.startswith('48;5;'): st['background']=col(c[5:])
        elif c.startswith('38;5;'): st['color']=col(c[5:])
        elif c=='1': st['font-weight']='bold'
        elif c=='22': st.pop('font-weight',0)
        elif c=='2': st['opacity']='.6'
    elif part: res+=f'<span style="{";".join(f"{a}:{b}" for a,b in st.items())}">{html.escape(part)}</span>'
open(sys.argv[2],'w').write(f'<meta charset=utf-8><body style="background:#111;color:#ddd;margin:10px"><pre style="font:14px/17px Menlo">{res}</pre>')
