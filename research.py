"""These notes are private leads, never assets or issued volume."""
import re, math
from decimal import Decimal as D
from workflow import need, field, valid_version, first_value, encode, audit
from catalog import STAGES

WEIGHTS=(20,20,15,15,10,10,10)
def amount(v,negative=False,limit=10**12):
    if v is None or v=="":return None
    need(type(v) in (int,float) and -limit<=v<=limit and math.isfinite(v) and (v>=0 or negative),'数值无效或超出范围')
    return v

def save(c,b):
    i=field(b,'id',70);need(re.fullmatch(r'IN-[a-zA-Z0-9_-]+',i),'内部编号须以 IN- 开头')
    last=first_value(c,'SELECT doc FROM leads WHERE id=? ORDER BY v DESC LIMIT 1',(i,))
    v=valid_version(b,True)
    need((last['version'] if last else 0)==v,'线索版本已更新，请重新加载。',409)
    base={k:field(b,k,n,k in ['name','stage']) for k,n in [('name',180),('stage',25),('evidence',4000),('notes',4000),('currency',8)]}
    need(base['currency'] in ('','USD','SGD','HKD','CNY','EUR'),'核对币种')
    need(base['stage'] in STAGES,'阶段无效')
    base.update({k:amount(b.get(k),k=='annual_net') for k in ['reported_quantity','verified_quantity','buy','sell','fees','annual_net','fixed_cost']})
    scores=b.get('scores',[None]*7)
    need(isinstance(scores,list) and len(scores)==7,'内评分项应为七项')
    scores=[amount(x,limit=100) for x in scores]
    need(base['evidence'] or (base['stage']=='Potential' and base['verified_quantity'] is None and all(v is None for v in scores)), '阶段、已核数量或评分需要提供依据。')
    out={'margin':None,'payback':None,'score':None}
    if base['currency'] and all(base[k] is not None for k in ('verified_quantity','buy','sell','fees')):
        qty,buy,sell,fees=[D(str(base[k])) for k in ('verified_quantity','buy','sell','fees')]
        out['margin']=float(round(qty*(sell-buy)-fees,2))
    if (base['annual_net'] or 0)>0 and base['fixed_cost'] is not None:
        years=D(str(base['fixed_cost']))/D(str(base['annual_net']))
        if years<=10**15:out['payback']=float(round(years,4))
    if None not in scores and scores[0]>0 and scores[2]>0:
        out['score']=round(sum(w*x for w,x in zip(WEIGHTS,scores))/100,2)
    doc=dict(base,id=i,version=v+1,scores=scores,result=out)
    c.execute('INSERT INTO leads VALUES(?,?,?)',(i,v+1,encode(doc)))
    audit(c,'internal_research',i,v+1)
    return {'lead':doc}
