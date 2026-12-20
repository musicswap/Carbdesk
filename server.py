"""Two separate loopback servers, with no publishing credentials or third-party requests."""
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from contextlib import closing
import argparse, threading,io,json,sqlite3,secrets,sys
import workflow as flow
import bridge
from catalog import SOURCES,ASSETS

ROOT=Path(__file__).resolve().parent
READER={'/':'reader.html','/reader.js':'reader.js','/theme.css':'theme.css'}
STAFF={'/':'editor.html','/editor':'editor.html','/editor.js':'editor.js','/research':'research.html','/research.js':'research.js','/theme.css':'theme.css'}
ROUTES={'/api/1rwa/receipt'} | {'/api/'+s for s in ('sources','export','drafts','review','generate','preview','revoke','research')}
TYPES={'.html':'text/html','.js':'text/javascript','.css':'text/css'}

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,status,data,typ='application/json'):
        payload=data if type(data)==bytes else flow.encode(data).encode()
        self.send_response(status)
        self.send_header('Content-Type',typ+'; charset=utf-8')
        self.send_header('Content-Length',str(len(payload)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'")
        self.end_headers();self.wfile.write(payload)

    def request_body(self):
        f=flow.need
        f(self.headers.get('Origin')==self.server.origin,'仅允许本机编辑台提交。',403)
        f(secrets.compare_digest(self.headers.get('X-CarbDesk-Token','').encode(),self.server.token.encode()),'请刷新编辑台。',403)
        f(self.headers.get_content_type()=='application/json','请求须为 JSON。',415)
        raw=self.headers.get('Content-Length','')
        f(raw.isdecimal() and len(raw)<9 and 0<int(raw)<=131072,'请求长度无效。',413)
        v=json.loads(self.rfile.read(int(raw)))
        f(type(v) is dict,'无效请求。')
        return v

    def handle_api(self):
        server=self.server;staff=server.staff
        flow.need(self.headers.get('Host')==server.origin.split('://')[1],'请使用启动时列出的地址。',403)
        u=urlsplit(self.path);path=u.path
        ispost=self.command=='POST'
        pathmap=STAFF if staff else READER
        if not ispost and path in pathmap:
            file=ROOT/'web'/pathmap[path]
            return self.reply(200,file.read_bytes(),TYPES[file.suffix])
        if path=='/favicon.ico':return self.reply(204,b'')
        flow.need(path.startswith('/api/') and (staff or (not ispost and path=='/api/public')),'未提供此接口。',404)
        if ispost:flow.need(path in ROUTES,'不存在的操作。',404)
        body=self.request_body() if ispost else None
        with closing(sqlite3.connect(server.db,timeout=8)) as c,c:
            if not staff:c.execute('PRAGMA query_only=ON')
            c.execute('BEGIN IMMEDIATE' if ispost else 'BEGIN')
            if ispost and path=='/api/1rwa/receipt':
                result=bridge.acknowledge(c,body)
            elif ispost:
                result=flow.mutate(c,path.split('/')[-1],body)
                if path=='/api/preview':result['preview_url']=server.reader_origin+'/#article/'+result['article']['id']
            elif path=='/api/public':result=flow.public(c)
            elif path=='/api/workspace':
                rows=flow.many(c,'SELECT doc FROM revisions r WHERE v=(SELECT MAX(v) FROM revisions WHERE id=r.id) ORDER BY rowid')
                sources=[dict(s,rule=flow.policy(c,s['url']),
                              rights='allowed' if flow.permitted(c,s['url'],'manual') else 'blocked')
                         for s in SOURCES]
                result=dict(csrf=server.token,articles=[flow.staff_doc(c,d) for d in rows],sources=sources,assets=ASSETS)
            elif path=='/api/sources':
                result=dict(history=flow.many(c,'SELECT doc FROM source_rules ORDER BY rowid DESC'))
            elif path=='/api/history':
                i=parse_qs(u.query).get('id',[''])[0]
                result=dict(articles=[flow.staff_doc(c,d) for d in flow.many(c,'SELECT doc FROM revisions WHERE id=? ORDER BY v DESC',(i,))])
            elif path=='/api/1rwa/events':result=bridge.events(c)
            elif path=='/api/desk':
                result=dict(csrf=server.token,leads=flow.many(c,'SELECT doc FROM leads l WHERE v=(SELECT MAX(v) FROM leads WHERE id=l.id) ORDER BY rowid DESC'),
                    inbox=list(bridge.eligible(c)),
                    log=[dict(zip(('ts','action','ref','v'),r)) for r in c.execute('SELECT * FROM log ORDER BY rowid DESC LIMIT 100')])
            else:raise flow.Rejected('未提供此接口。',404)
        self.reply(200,result)

    def do_GET(self):
        try:self.handle_api()
        except flow.Rejected as e:self.reply(e.status,{'error':str(e)})
        except (ValueError,UnicodeError,RecursionError):self.reply(400,{'error':'请核实输入内容。'})
        except sqlite3.Error:self.reply(409,{'error':'本机数据库繁忙或版本冲突，请重试。'})
    do_POST=do_GET

def start(path,reader_port=0,staff_port=0):
    flow.init(path);services=[]
    try:
        for staff,port in ((False,reader_port),(True,staff_port)):
            s=ThreadingHTTPServer(('127.0.0.1',port),Handler)
            s.db=path;s.staff=staff;s.token=secrets.token_urlsafe(32) if staff else ''
            s.origin='http://127.0.0.1:'+str(s.server_port)
            s.reader_origin=services[0].origin if staff else s.origin
            threading.Thread(target=s.serve_forever,kwargs={'poll_interval':0.1},daemon=True).start()
            services.append(s)
        return services
    except BaseException:
        for s in services:s.shutdown();s.server_close()
        raise

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--db',type=Path,default=ROOT/'state'/'local.sqlite3')
    ap.add_argument('--reader',type=int,default=8740)
    ap.add_argument('--admin',type=int,default=8741)
    args=ap.parse_args()
    args.db.parent.mkdir(exist_ok=True,parents=True,mode=0o700)
    s,t=start(args.db,args.reader,args.admin)
    print('读者站',s.origin,'\n编辑台',t.origin+'/editor','\n研究台',t.origin+'/research','\n本机试运行。按 Ctrl+C 停止。',flush=True)
    try:threading.Event().wait()
    except KeyboardInterrupt:
        for svc in (s,t):svc.shutdown();svc.server_close()
