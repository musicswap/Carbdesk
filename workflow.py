"""Loopback-only editorial workflow. No external publication or asset writes."""
import contextlib, datetime as dt, json, re, sqlite3
from catalog import ASSETS, ARTICLES, SOURCES, AS_OF, DEMO, LICENCE, SG, STAGES, HK1, HK2

def now():return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
def encode(obj):return json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False)
class Rejected(ValueError):
    def __init__(self,reason,status=400):super().__init__(reason);self.status=status
def need(ok,msg,status=400):
    if not ok:raise Rejected(msg,status)
def field(data,key,n=200,required=True):
    v=data.get(key,'')
    need(type(v) is str and len(v)<=n and (not required or v.strip()) and '\x00' not in v,'请核对字段 '+key)
    return v.strip()
def valid_version(d,zero=False):
    v=d.get('version')
    need(type(v) is int and (0 if zero else 1)<=v<2**53,'版本号不正确')
    return v
def first_value(conn,sql,params=()):
    row=conn.execute(sql,params).fetchone()
    return json.loads(row[0]) if row else None
def many(conn,sql,params=()):return [json.loads(r[0]) for r in conn.execute(sql,params)]
def audit(c,action,ref,v):c.execute("INSERT INTO log(ts,action,ref,v) VALUES(?,?,?,?)",(now(),action,ref,v))
def init(path):
    with contextlib.closing(sqlite3.connect(path,timeout=10)) as c, c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS revisions(id TEXT,v INTEGER,doc TEXT,PRIMARY KEY(id,v));
        CREATE TABLE IF NOT EXISTS visible(id TEXT PRIMARY KEY,v INTEGER);
        CREATE TABLE IF NOT EXISTS log(ts TEXT,action TEXT,ref TEXT,v INTEGER);
        CREATE TABLE IF NOT EXISTS packets(event TEXT PRIMARY KEY,id TEXT,v INTEGER,doc TEXT,active INTEGER);
        CREATE TABLE IF NOT EXISTS inbox(event TEXT PRIMARY KEY,id TEXT,v INTEGER,doc TEXT,active INTEGER);
        CREATE TABLE IF NOT EXISTS receipts(event TEXT PRIMARY KEY, status TEXT NOT NULL
            CHECK(status IN ('accepted','rejected')), note TEXT NOT NULL, at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS leads(id TEXT,v INTEGER,doc TEXT,PRIMARY KEY(id,v));
        CREATE TABLE IF NOT EXISTS setup(k TEXT PRIMARY KEY);
        """)
        c.execute("BEGIN IMMEDIATE")
        if c.execute("INSERT OR IGNORE INTO setup VALUES('seed_v1')").rowcount:
            for row in ARTICLES:
                item={**row,'source_date':src(row['source'])['date'],'version':1,'status':'preview','rights':'allowed','reviewed':True}
                c.execute("INSERT INTO revisions VALUES(?,?,?)",(item['id'],1,encode(item)))
                c.execute("INSERT INTO visible VALUES(?,1)",(item['id'],))
                audit(c,'seed_local',item['id'],1)

def src(url):return next((s for s in SOURCES if s['url']==url),{})
def byid(i):return next((a for a in ASSETS if a['id']==i),{})
def latest(c,i):return first_value(c,"SELECT doc FROM revisions WHERE id=? ORDER BY v DESC LIMIT 1",(i,))
def check(d):
    s=src(d['source'])
    need(s.get('rights')=='allowed' and d['rights']=='allowed','来源或稿件未获本地演练许可，无法继续。',403)
    need(d['status']!='revoked','已撤回，停止使用。',403)
    if d['id']=='CD-HK24':
        need(d['source']==HK2 and d['asset_id']=='RW-HK24','历史发售样稿与出处不匹配。')
        need(src(HK1).get('rights')=='allowed','筹备证据缺少使用权限。',403)
    if d['id']=='CD-SG23':need(d['source']==SG and d['source_date']=='2023','2023 样本编号不可用于其他年份。')
    if d['asset_id']:
        a=byid(d['asset_id'])
        need(a and a['stage']==d['stage'],'档案不存在或阶段有变化，请重新核对。',409)
        if a['fictional']:
            need(d['source']==DEMO and '虚构' in d['body'] and '虚构' in d['summary'],'演练项目须明确标注虚构。')
        else:
            need(d['source'] in [e['url'] for e in a['evidence']],'来源不属于这个项目。')
            need(not(d['source']==HK1 and d['stage']=='Tokenized'),'筹备讲话不能单独证明已发行。')
    else:need(not d['stage'] and d['source']!=DEMO,'未关联档案时不能设置阶段，虚构案例须关联。')
def public(c):
    docs=many(c,'SELECT r.doc FROM visible x JOIN revisions r ON x.id=r.id AND x.v=r.v ORDER BY r.rowid')
    allowed=[]
    for item in docs:
        try:check(item)
        except Rejected:continue
        if item['reviewed'] and item['status']=='preview':
            if item['source']==SG and LICENCE not in item['body']:
                item['body']+='\n\nSingapore Department of Statistics · Greenhouse Gas Emissions By Sector, Annual · data.gov.sg · Singapore Open Data Licence v1.0 · '+LICENCE
            allowed.append({k:item[k] for k in ['id','title','body','summary','category','source','asset_id','stage','version','source_date']})
    return dict(as_of=AS_OF,articles=allowed,assets=[dict(a,evidence=[e for e in a['evidence'] if src(e['url']).get('rights')=='allowed']) for a in ASSETS if any(d['asset_id']==a['id'] for d in allowed)])
def generate(d):
    v=d['version'];a=d['asset_id'];i=d['id'];key=f"{i}:{a or 'editorial'}:v{v}"
    source=d['source']
    credited=source
    if source==SG:credited+=' · Singapore Department of Statistics · Greenhouse Gas Emissions By Sector, Annual · data.gov.sg · Singapore Open Data Licence v1.0 '+LICENCE
    if source==DEMO:credited='虚构演练，不代表真实项目或发行意向。'
    if source==HK2 and i=='CD-HK24':credited+='\n筹备讲话 · '+HK1
    notice='\n来源 · '+credited
    text=' '.join(d['body'].split()); brief=d['summary'];title=d['title']
    cut=lambda x,n:x if len(x)<=n else x[:n-1]+'…'
    event=dict(event_id=key,article_id=i,asset_id=a,stage=d['stage'],source=source,version=v,action='preview_link_only',apply_stage=False,include_in_aum=False,auto_publish=False) if a else None
    return dict(event_id=key,status='draft',auto_publish=False,original_source=source,
        site='【官网待审稿】'+title+'\n\n'+d['body']+notice,
        community='【社群待审稿】'+cut(title,42)+'\n'+cut(brief,130)+'\n你最想核对哪一项依据？'+notice,
        weekly='【周报待审稿】'+cut(brief,80)+notice,
        video='【口播待审稿】\n开场　'+title+'\n关键事实　'+cut(text,120)+'\n下一步　'+cut(brief,85)+'\n片尾注明数据时点与来源。'+notice,rwa=event)
def record(c,d):
    c.execute('UPDATE revisions SET doc=? WHERE id=? AND v=?',(encode(d),d['id'],d['version']))
def disable(c,i,remove=False):
    c.execute("UPDATE packets SET active=0 WHERE id=?",(i,))
    c.execute("UPDATE inbox SET active=0 WHERE id=?",(i,))
    if remove:c.execute("DELETE FROM visible WHERE id=?",(i,))
def mutate(c,action,b):
    need(type(b) is dict,'缺少 JSON 对象')
    if action=='research':
        from research import save
        return save(c,b)
    i=field(b,'id',70)
    need(re.fullmatch(r'CD-[a-zA-Z0-9]+(?:[-_][a-zA-Z0-9]+)*',i),'文章编号须使用 CD- 前缀。')
    d=latest(c,i)
    if action!='drafts':need(d is not None,'未找到稿件。',404)
    old=valid_version(b,action=='drafts')
    need(old==(d['version'] if d else 0),'版本冲突，请刷新。',409)
    if action=='drafts':
        need(not d or d['status']!='revoked','已撤回编号禁止覆盖。',403)
        a=field(b,'asset_id',70,False);stage=field(b,'stage',32,False)
        need((not a and not stage) or (a and stage and byid(a).get('stage')==stage),'项目及阶段不匹配。')
        category=field(b,'category',30);need(category in ['项目观察','数据图解','深度解读'],'栏目无效。')
        url=field(b,'source',900)
        need(url.startswith('https://') and not any(x.isspace() for x in url),'需填写 HTTPS 来源。')
        rights=field(b,'rights',20);need(rights in ('allowed','private','review'),'使用范围无效')
        if rights=='allowed' and src(url).get('rights')!='allowed':rights='review'
        date=src(url).get('date','待核')
        if url==SG:
            date=field(b,'source_date',10,False) or (d.get('source_date') if d and d['source']==url else None) or src(SG)['date']
            need(date=='待核' or re.fullmatch(r'[0-9]{4}',date),'该数据集为年度数据，请只填写年份。')
        v=old+1
        d=dict(id=i,version=v,title=field(b,'title',180),body=field(b,'body',16000),summary=field(b,'summary',500),
               category=category,rights=rights,source=url,source_date=date,asset_id=a,stage=stage,status='draft',reviewed=False)
        disable(c,i,rights!='allowed')
        c.execute('INSERT INTO revisions VALUES(?,?,?)',(i,v,encode(d)))
        audit(c,'draft',i,v)
        return {'article':d}
    need(d is not None,'未找到稿件。',404)
    if action=='revoke':
        disable(c,i,True);d.update(status='revoked',reviewed=False)
    else:
        check(d)
        if action=='review':
            d['reviewed']=True
            if d['status']=='draft':d['status']='reviewed'
        elif action=='generate':
            need(d['reviewed'],'本版本须复核后才能生成。',409)
            p=generate(d)
            for table,payload in [('packets',p),('inbox',p['rwa'])]:
                if payload is None:continue
                previous=first_value(c,f'SELECT doc FROM {table} WHERE event=?',(p['event_id'],))
                need(previous is None or previous==payload,'同一事件内容冲突，需新建版本。',409)
                c.execute(f'INSERT OR IGNORE INTO {table} VALUES(?,?,?,?,1)',(p['event_id'],i,old,encode(payload)))
            if d['status']!='preview':d['status']='queued'
            record(c,d);audit(c,action,i,old);return {'packet':p,'article':d}
        elif action=='preview':
            need(d['reviewed'] and c.execute('SELECT 1 FROM packets WHERE id=? AND v=? AND active=1',(i,old)).fetchone(),'请先生成复核后的草稿。',409)
            d['status']='preview'
            c.execute('INSERT OR REPLACE INTO visible VALUES(?,?)',(i,old))
        else:raise Rejected('未知操作',404)
    record(c,d);audit(c,action,i,old);return {'article':d}
