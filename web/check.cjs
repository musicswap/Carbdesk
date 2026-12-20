'use strict';
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const context = vm.createContext({URL});
const file = path.join(__dirname, 'engine.js');
vm.runInContext(fs.readFileSync(file, 'utf8'), context, {filename: file, timeout: 2000});
const makePacket = context.makePacket;
assert.equal(typeof makePacket, 'function');
const source = 'https://data.gov.sg/datasets/example/view';
const example = Object.freeze({
  title: '碳信用登记之后，还缺哪些证据？',
  body: '登记信息只能说明项目已登记。签发和持有情况需另核。\n核对时记下日期。',
  source, rights: 'allowed', reviewed: true, article_id: 'CD-SG-001',
  asset_id: 'RW-006', stage: 'Potential', version: 1
});
let cases = 0;
function accept(obj) {
  ++cases;
  const r = makePacket(obj);
  assert.equal(r.ok, true, r.reason);
  const p = r.packet;
  assert.equal(p.status, 'draft');
  assert.equal(p.auto_publish, false);
  assert.equal(p.rwa.action, 'preview_link_only');
  for (const k of ['apply_stage','include_in_aum','auto_publish']) assert.equal(p.rwa[k], false);
  for (const k of ['asset_id','article_id','version','stage','source']) assert.equal(p.rwa[k], obj[k]);
  assert.equal(p.rwa.event_id, p.event_id);
  assert.equal(new Set([p.site,p.community,p.weekly]).size, 3);
  for (const v of [p.site,p.community,p.weekly]) {
    assert.equal(typeof v, 'string');
    assert.match(v, /待审稿/);
    assert.ok(v.includes(obj.source));
  }
  return p;
}
function reject(obj) {
  ++cases;
  const r = makePacket(obj);
  assert.deepEqual(Object.keys(r).sort(), ['ok','reason']);
  assert.equal(r.ok, false);
  assert.match(r.reason, /[\u4e00-\u9fff]/);
  for(const privateField of [example.title, example.body, example.asset_id, example.article_id, example.source, 'PRIVATE_MARKER']) {
    assert.equal(JSON.stringify(r).includes(privateField), false);
  }
}
const one = accept(example);
assert.ok(one.site.includes(example.body));
assert.ok(one.weekly.includes('登记信息只能说明项目已登记。'));
assert.ok(!one.weekly.includes('签发和持有'));
for(const v of [one.site, one.community, one.weekly, one.original_source]) {
  assert.ok(v.includes('Singapore Open Data Licence v1.0 · https://data.gov.sg/open-data-licence'));
}
assert.deepEqual(one, accept(example));
assert.notEqual(one.event_id, accept({...example,version:2}).event_id);
assert.notEqual(one.event_id, accept({...example,article_id:'CD-003'}).event_id);
assert.notEqual(one.event_id, accept({...example,asset_id:'RW-007'}).event_id);
for(const stage of ['Potential','Exploring','Pipeline','Announced','Tokenized','Markets']) accept({...example, stage});
for(const s of ['https://example.org/project/1','https://data.gov.sg.example.org/abc','https://example.org/?url=https://data.gov.sg/']) {
  assert.ok(!accept({...example,source:s}).site.includes('Open Data Licence'));
}
const long = accept({...example, body:'碳🌿'.repeat(200), unapproved_field: 'PRIVATE_MARKER'});
assert.ok(Array.from(long.community.split('\n')[1]).length <= 122);
assert.ok(Array.from(long.weekly.split('\n')[0]).length < 80);
assert.ok(!JSON.stringify(long).includes('PRIVATE_MARKER'));
for(const v of [null, undefined, [], {}, false, 'PRIVATE_MARKER']) reject(v);
for(const k of Object.keys(example)) {
  const copy = {...example}; delete copy[k]; reject(copy);
}
for(const [k,values] of Object.entries({
  rights:['private','review',null,true,'ALLOWED','PRIVATE_MARKER'],
  reviewed:[null,1,'true',false],
  title:['   ',null], body:['  ',false],
  source:['','  ','http://example.org','https://','https:///example.org','https://bad name.org',
    'https://PRIVATE_MARKER@example.org','https://example.org\nPRIVATE_MARKER','javascript:void(0)','https://example.org:123456'],
  article_id:['CD-', 'RW-SG', null, 'CD-no spaces'], asset_id:['RW-', 'CD-a', 0, 'RW-?'],
  stage:['potential','Published',0,'PRIVATE_MARKER'], version:[0,1.2,'2',-1,NaN,Infinity,Number.MAX_SAFE_INTEGER+1]
})) for(const value of values) reject({...example, [k]:value});
console.log('PASS · ' + cases + ' local packet cases');
