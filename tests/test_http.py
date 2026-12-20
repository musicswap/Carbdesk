import unittest, json, tempfile, http.client, pathlib
from server import start
from catalog import SG,HK1,HK2,LICENCE
from unittest.mock import patch
import workflow

class Roundtrip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.r,cls.w=start(pathlib.Path(cls.tmp.name)/'test.db')
    @classmethod
    def tearDownClass(cls):
        for s in (cls.r,cls.w):s.shutdown();s.server_close()
        cls.tmp.cleanup()
    def call(self,s,path,obj=None,code=200,token=None,origin=None):
        http=http_client(s)
        heads={'Origin':origin or s.origin,'X-CarbDesk-Token':token if token is not None else s.token,'Content-Type':'application/json'}
        body=json.dumps(obj).encode() if obj is not None else None
        try:
            http.request('POST' if body else 'GET',path,body,heads)
            resp=http.getresponse()
            data=resp.read()
            self.assertEqual(resp.status,code,(path,data[:180]))
            self.assertEqual(resp.getheader('Cache-Control'),'no-store')
            return json.loads(data) if 'application/json' in resp.getheader('Content-Type') else data.decode()
        finally:http.close()
    def test_distinct_origins(self):
        self.assertIn('reader.js',self.call(self.r,'/'))
        for p in ['/editor','/editor.js','/research','/api/workspace','/api/desk','/api/history?id=CD-HK24','/catalog.py']:
            self.call(self.r,p,code=404)
        self.call(self.r,'/api/review',{},404)
        self.call(self.w,'/api/review',{},403,token='')
        self.call(self.w,'/api/review',{},403,origin=self.r.origin)
        for p in ['/editor','/editor.js','/research','/research.js','/theme.css']:
            self.assertTrue(len(self.call(self.w,p))>60)
        self.assertTrue(self.call(self.w,'/api/workspace')['csrf'])
        self.assertNotIn('csrf',self.call(self.r,'/api/public'))
    def test_ui_workflow(self):
        req=lambda op,o:self.call(self.w,'/api/'+op,o)
        draft=dict(id='CD-WIRE',title='本地校验',body='只做历史记录。',source=HK2,rights='allowed',category='项目观察',summary='有出处。',asset_id='RW-HK24',stage='Tokenized',version=0)
        doc=req('drafts',draft)['article']
        ref=dict(id=doc['id'],version=doc['version'])
        self.assertEqual(doc['status'],'draft')
        self.call(self.w,'/api/generate',ref,409)
        req('review',ref)
        first=req('generate',ref)['packet']
        self.assertIn('口播',first['video'])
        self.assertFalse(first['rwa']['include_in_aum'])
        self.assertEqual(first,req('generate',ref)['packet'])
        self.assertEqual(sum(e['article_id']=='CD-WIRE' for e in self.call(self.w,'/api/desk')['inbox']),1)
        out=req('preview',ref)
        self.assertTrue(out['preview_url'].startswith(self.r.origin))
        self.assertIn('CD-WIRE',str(self.call(self.r,'/api/public')))
        self.assertEqual(len(self.call(self.w,'/api/history?id=CD-WIRE')['articles']),1)
        req('revoke',ref)
        self.assertNotIn('CD-WIRE',str(self.call(self.r,'/api/public')))
        self.assertNotIn('CD-WIRE',str(self.call(self.w,'/api/desk')['inbox']))
    def test_research(self):
        d=dict(id='IN-OFFLINE',name='仅限研究台的核对记录',version=0,stage='Potential',reported_quantity=5000,buy=3,sell=4,fees=10,currency='USD')
        x=self.call(self.w,'/api/research',d)['lead']
        self.assertIsNone(x['result']['margin'])
        self.assertIsNone(x['result']['score'])
        self.assertIsNone(x['verified_quantity'])
        self.call(self.w,'/api/research',d,409)
        d.update(version=1,verified_quantity=1000,fixed_cost=10000,annual_net=5000,scores=[100]*7)
        self.call(self.w,'/api/research',d,400)
        d.update(evidence='虚构凭据，测试计算。')
        out=self.call(self.w,'/api/research',d)['lead']['result']
        self.assertEqual(out,dict(margin=990.0,score=100,payback=2))
        d.update(version=2,scores=[0]+[100]*6,annual_net=-1)
        out=self.call(self.w,'/api/research',d)['lead']['result']
        self.assertIsNone(out['score']);self.assertIsNone(out['payback'])
        self.assertNotIn('IN-OFFLINE',str(self.call(self.r,'/api/public')))
        self.assertNotIn('IN-OFFLINE',str(self.call(self.w,'/api/workspace')))
        self.assertIn('IN-OFFLINE',str(self.call(self.w,'/api/desk')))
    def test_sg_year_and_sources(self):
        d=dict(id='CD-TEST-22',version=0,source=SG,source_date='2022',title='历史统计',body='请单看当年。',summary='年度数据',rights='allowed',category='数据图解')
        self.call(self.w,'/api/drafts',d)
        del d['source_date'];d['version']=1
        self.assertEqual(self.call(self.w,'/api/drafts',d)['article']['source_date'],'2022')
        ref=dict(id=d['id'],version=2)
        for op in ('review','generate','preview'):self.call(self.w,'/api/'+op,ref)
        a=next(x for x in self.call(self.r,'/api/public')['articles'] if x['id']==d['id'])
        self.assertIn(LICENCE,a['body'])
        with patch.dict(workflow.src(HK1),rights='review'):
            self.assertNotIn(HK1,str(self.call(self.r,'/api/public')))
            self.call(self.w,'/api/generate',dict(id='CD-HK24',version=1),403)

def http_client(s):
    return http.client.HTTPConnection('127.0.0.1',s.server_port,timeout=5)
