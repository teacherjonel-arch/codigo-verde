"""Código Verde: WSGI + SQLite. Python 3.11+; no dependencias para ejecución local."""
import os, json, sqlite3, secrets, hashlib, hmac, time, csv, io, re, mimetypes
from pathlib import Path
from contextlib import closing
from http.cookies import SimpleCookie
from wsgiref.simple_server import make_server, WSGIServer
from socketserver import ThreadingMixIn
ROOT=Path(__file__).resolve().parent
CONTENT=json.loads((ROOT/'public/content.json').read_text(encoding='utf-8'))
DB=Path(os.getenv('DB_PATH', str(ROOT/'data/codigo_verde.sqlite3')))
TTL=86400*7
SECURE=os.getenv('COOKIE_SECURE','0')=='1'

def digest(s): return hashlib.sha256(s.encode()).hexdigest()
def db():
    DB.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(DB, timeout=15); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); c.execute('PRAGMA busy_timeout=15000'); return c

def init():
    with closing(db()) as c, c:
        c.execute('PRAGMA journal_mode=WAL')
        c.executescript('''CREATE TABLE IF NOT EXISTS classes(id TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS students(id TEXT PRIMARY KEY, class_id TEXT NOT NULL REFERENCES classes(id), alias TEXT NOT NULL, code_hash TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, role TEXT NOT NULL, student_id TEXT REFERENCES students(id), expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS answers(student_id TEXT REFERENCES students(id), mission INTEGER, question INTEGER, choice INTEGER, correct INTEGER, PRIMARY KEY(student_id,mission,question));
CREATE TABLE IF NOT EXISTS reports(student_id TEXT PRIMARY KEY REFERENCES students(id), body TEXT NOT NULL, grade TEXT, feedback TEXT, submitted INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS attempts(key TEXT PRIMARY KEY, count INTEGER NOT NULL, window INTEGER NOT NULL);''')
init()

class APIError(Exception):
    def __init__(self,status,msg): self.status=status; self.msg=msg

def fail(msg,status=400): raise APIError(status,msg)
def payload(e):
    try:
        n=int(e.get('CONTENT_LENGTH') or 0)
        if n>50000: fail('Solicitud demasiado grande.',413)
        x=json.loads(e['wsgi.input'].read(n) or b'{}'); assert isinstance(x,dict); return x
    except APIError: raise
    except Exception: fail('Datos inválidos.')
def clean(x,n=100): return str(x or '').strip()[:n]
def session(c,e):
    k=SimpleCookie(); k.load(e.get('HTTP_COOKIE','')); t=k.get('cv_session')
    if not t: return None
    return c.execute('SELECT * FROM sessions WHERE token_hash=? AND expires>?',(digest(t.value),int(time.time()))).fetchone()
def require(s,role):
    if not s or s['role']!=role: fail('Acceso no autorizado.',403)
def login(c,role,sid=None):
    t=secrets.token_urlsafe(32); c.execute('DELETE FROM sessions WHERE expires<=?',(int(time.time()),)); c.execute('INSERT INTO sessions VALUES(?,?,?,?)',(digest(t),role,sid,int(time.time())+TTL)); return 'cv_session='+t+'; Path=/; HttpOnly; SameSite=Strict; Max-Age='+str(TTL)+('; Secure' if SECURE else '')
def limit(c,key):
    now=int(time.time()); r=c.execute('SELECT * FROM attempts WHERE key=?',(key,)).fetchone()
    if r and now-r['window']<300 and r['count']>=15: fail('Demasiados intentos. Intenta nuevamente en unos minutos.',429)
    if not r or now-r['window']>=300: c.execute('INSERT OR REPLACE INTO attempts VALUES(?,?,?)',(key,1,now))
    else: c.execute('UPDATE attempts SET count=count+1 WHERE key=?',(key,))
    c.commit()
def progress(c,sid):
    rows=c.execute('SELECT mission,question,choice FROM answers WHERE student_id=? AND correct=1',(sid,)).fetchall(); solved={f"{r['mission']}-{r['question']}":r['choice'] for r in rows}; score=sum(CONTENT['missions'][r['mission']]['questions'][r['question']]['points'] for r in rows)
    r=c.execute('SELECT * FROM reports WHERE student_id=?',(sid,)).fetchone(); report=None if not r else {'body':json.loads(r['body']),'grade':json.loads(r['grade']) if r['grade'] else None,'feedback':r['feedback'] or ''}
    return {'solved':solved,'score':score,'report':report}
def complete(p,m): return all(f'{m}-{i}' in p['solved'] for i in range(len(CONTENT['missions'][m]['questions'])))
def dispatch(c,e,path,method):
    s=session(c,e); headers=[]; d=payload(e) if method=='POST' else {}
    if method=='POST' and e.get('HTTP_X_CV_REQUEST')!='1': fail('Solicitud no permitida.',403)
    if path=='/api/session' and method=='GET':
        if not s: return {'role':None},headers
        if s['role']=='teacher': return {'role':'teacher'},headers
        st=c.execute('SELECT alias FROM students WHERE id=?',(s['student_id'],)).fetchone(); return {'role':'student','alias':st['alias'],'progress':progress(c,s['student_id'])},headers
    if path=='/api/login' and method=='POST':
        role=d.get('role'); key='login:'+e.get('REMOTE_ADDR','unknown')
        if role=='teacher': limit(c,key+':teacher')
        elif role=='student': limit(c,key+':student:'+digest(clean(d.get('code'),100).upper()))
        if role=='teacher':
            pwd=os.getenv('TEACHER_PASSWORD',''); supplied=str(d.get('password',''))
            if len(pwd)<16: fail('El administrador debe configurar TEACHER_PASSWORD (mínimo 16 caracteres).',503)
            if not hmac.compare_digest(supplied.encode(),pwd.encode()): fail('Credenciales incorrectas.',401)
            headers.append(('Set-Cookie',login(c,'teacher'))); return {'role':'teacher'},headers
        if role=='student':
            code=clean(d.get('code'),100).upper(); st=c.execute('SELECT * FROM students WHERE code_hash=?',(digest(code),)).fetchone()
            if not st: fail('Código individual incorrecto.',401)
            headers.append(('Set-Cookie',login(c,'student',st['id']))); return {'role':'student','alias':st['alias'],'progress':progress(c,st['id'])},headers
        fail('Rol inválido.')
    if path=='/api/logout' and method=='POST':
        if s: c.execute('DELETE FROM sessions WHERE token_hash=?',(s['token_hash'],))
        headers.append(('Set-Cookie','cv_session=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict'+('; Secure' if SECURE else ''))); return {},headers
    if path=='/api/answer' and method=='POST':
        require(s,'student'); sid=s['student_id']; m=d.get('mission'); q=d.get('question'); a=d.get('choice')
        if type(m)!=int or type(q)!=int or type(a)!=int or not 0<=m<3 or not 0<=q<len(CONTENT['missions'][m]['questions']): fail('Pregunta inválida.')
        item=CONTENT['missions'][m]['questions'][q]
        if not 0<=a<len(item['options']): fail('Opción inválida.')
        p=progress(c,sid)
        if any(not complete(p,i) for i in range(m)): fail('Completa las misiones anteriores.',403)
        if f'{m}-{q}' in p['solved']: return {'correct':True,'feedback':item['feedback'],'progress':p},headers
        correct=a==item['answer']
        if correct: c.execute('INSERT OR IGNORE INTO answers VALUES(?,?,?,?,1)',(sid,m,q,a))
        return {'correct':correct,'feedback':item['feedback'] if correct else item['hints'][a],'progress':progress(c,sid)},headers
    if path=='/api/report' and method=='POST':
        require(s,'student'); sid=s['student_id']; p=progress(c,sid)
        if not all(complete(p,i) for i in range(3)): fail('Completa primero las tres misiones.',403)
        body=d.get('body');
        if not isinstance(body,list) or len(body)!=3 or any(not isinstance(x,str) or not 20<=len(x.strip())<=3000 for x in body): fail('Escribe de 20 a 3000 caracteres en cada campo.')
        if p['report']: fail('Ya entregaste el informe.',409)
        c.execute('INSERT INTO reports VALUES(?,?,NULL,NULL,?)',(sid,json.dumps(body,ensure_ascii=False),int(time.time()))); return progress(c,sid),headers
    if path=='/api/classes' and method=='GET':
        require(s,'teacher'); return {'classes':[dict(r) for r in c.execute('SELECT * FROM classes ORDER BY name')]},headers
    if path=='/api/classes' and method=='POST':
        require(s,'teacher'); name=clean(d.get('name')); n=d.get('count')
        if not name or type(n)!=int or not 1<=n<=100: fail('Nombre y cantidad entre 1 y 100 requeridos.')
        cid=secrets.token_hex(8); c.execute('INSERT INTO classes VALUES(?,?)',(cid,name)); codes=[]
        for i in range(n):
            code=secrets.token_hex(8).upper(); alias=f'INV-{i+1:02d}'; sid=secrets.token_hex(12); c.execute('INSERT INTO students VALUES(?,?,?,?)',(sid,cid,alias,digest(code))); codes.append({'alias':alias,'code':code})
        return {'id':cid,'codes':codes},headers
    if path=='/api/results' and method=='POST':
        require(s,'teacher'); cid=clean(d.get('class_id')); rows=[]
        for st in c.execute('SELECT id,alias FROM students WHERE class_id=? ORDER BY alias',(cid,)):
            p=progress(c,st['id']); rows.append({'id':st['id'],'alias':st['alias'],**p})
        return {'students':rows},headers
    if path=='/api/grade' and method=='POST':
        require(s,'teacher'); sid=clean(d.get('student_id')); grade=d.get('grade'); fb=clean(d.get('feedback'),3000)
        if not isinstance(grade,list) or len(grade)!=3 or any(type(x)!=int or not 0<=x<=10 for x in grade): fail('Cada criterio vale de 0 a 10.')
        if not c.execute('SELECT 1 FROM reports WHERE student_id=?',(sid,)).fetchone(): fail('No hay informe.',404)
        c.execute('UPDATE reports SET grade=?,feedback=? WHERE student_id=?',(json.dumps(grade),fb,sid)); return {'ok':True},headers
    fail('Ruta no encontrada.',404)

def application(e,start):
    path=e.get('PATH_INFO','/'); method=e.get('REQUEST_METHOD','GET'); headers=[('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer'),('X-Frame-Options','DENY'),('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")]; status=200
    try:
        if path=='/health': body=b'ok'; typ='text/plain'
        elif path.startswith('/api/'):
            with closing(db()) as c, c: result,extra=dispatch(c,e,path,method)
            headers+=extra+[('Cache-Control','no-store')]; body=json.dumps(result,ensure_ascii=False).encode(); typ='application/json; charset=utf-8'
        elif method=='GET':
            p=ROOT/'public'/('index.html' if path=='/' else path.lstrip('/'))
            if not p.resolve().is_relative_to((ROOT/'public').resolve()) or not p.is_file(): fail('No encontrado.',404)
            body=p.read_bytes(); typ=mimetypes.guess_type(p)[0] or 'application/octet-stream'; typ+= '; charset=utf-8' if typ.startswith('text/') else ''
        else: fail('Método no permitido.',405)
    except APIError as x: status=x.status; body=json.dumps({'error':x.msg},ensure_ascii=False).encode(); typ='application/json; charset=utf-8'
    except Exception:
        import traceback; traceback.print_exc(); status=500; body=b'{"error":"Error interno."}'; typ='application/json'
    from http import HTTPStatus
    start(f'{status} {HTTPStatus(status).phrase}',headers+[('Content-Type',typ),('Content-Length',str(len(body)))]); return [body]

class Threaded(ThreadingMixIn,WSGIServer): daemon_threads=True
if __name__=='__main__':
    port=int(os.getenv('PORT','8000')); print(f'Código Verde en http://localhost:{port}',flush=True)
    with make_server('0.0.0.0',port,application,server_class=Threaded) as httpd: httpd.serve_forever()
