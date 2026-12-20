'use strict';

const el = id => document.getElementById(id);
const controls = [...el('fields').querySelectorAll('input,textarea,select')];
const labels = {allowed:'允许本地演练', review:'待核查', private:'内部专用', blocked:'不可用', revoked:'已撤销'};
const stages = {Potential:'研究候选', Exploring:'确认探索', Pipeline:'实质筹备', Announced:'正式公告', Tokenized:'已发行', Markets:'市场表现'};
const names = {article:'id',title:'title',summary:'summary',body:'body',source:'source',sourceDate:'source_date',category:'category',rights:'rights',asset:'asset_id'};
let workspace = null, current = null, dirty = false, busy = false;
let draft = null, channel = 'site';

const setText = (id, msg) => { el(id).textContent = msg; };
const setOptions = (id, pairs) => el(id).replaceChildren(...pairs.map(([value,label]) => new Option(label,value)));
const blocked = () => current?.status === 'revoked' || current?.rights === 'revoked';
const selected = () => workspace?.assets.find(a => a.id === el('asset').value);
const source = () => workspace?.sources.find(s => s.url === el('source').value.trim());
const key = () => ({id:current.id,version:current.version});
const canDiscard = () => !dirty || window.confirm('这篇稿件尚未保存，确认放弃修改？');

function notice(msg,error=false) {
  setText('notice',msg);
  el('notice').classList.toggle('error',error);
  setText('result',msg);
  el('result').classList.toggle('error',error);
}

async function request(path, payload) {
  const opts = {cache:'no-store', mode:'same-origin', redirect:'error'};
  if (payload !== undefined) {
    opts.method = 'POST';
    opts.headers = {'Content-Type':'application/json','X-CarbDesk-Token':workspace.csrf};
    opts.body = JSON.stringify(payload);
  }
  const res = await fetch('/api/'+path,opts);
  const reply = await res.json().catch(() => null);
  if (!res.ok || !reply) throw new Error(reply?.error || '本地接口未返回数据，请刷新工作区。');
  return reply;
}

function paintOutput() {
  const text = draft?.[channel];
  setText('output',!draft ? '暂无草稿。' : !text ? '这篇稿件未关联项目，无需生成项目档案。' :
    typeof text === 'string' ? text : JSON.stringify(text,null,2));
  for (const b of el('tabs').querySelectorAll('[data-out]')) {
    const on = b.dataset.out === channel;
    b.classList.toggle('ghost',!on);
    b.setAttribute('aria-pressed',String(on));
  }
}

function invalidate() {
  draft = null;
  el('download').disabled = true;
  el('preview').disabled = true;
  el('openPreview').hidden = true;
  el('openPreview').removeAttribute('href');
  el('consent').checked = false;
  el('revokePanel').hidden = true;
  el('revisions').replaceChildren();
  paintOutput();
}

function sync() {
  const existing = Boolean(current?.version);
  const locked = blocked();
  const s = source(), a = selected();
  const sourceValid = s && s.rights === 'allowed' && el('rights').value === 'allowed';
  const canAct = !busy && existing && !locked && !dirty && sourceValid;
  const isReady = canAct && current.reviewed;
  const canReview = canAct && !current.reviewed;
  el('fields').hidden = !current;
  el('picker').disabled = busy || !workspace;
  el('reload').disabled = busy;
  el('new').disabled = busy || !workspace;
  el('import').disabled = busy || !workspace;
  for (const c of controls) c.disabled = busy || locked;
  el('article').readOnly = existing;
  el('save').disabled = busy || !dirty || locked;
  el('undo').disabled = busy || !dirty;
  el('consent').disabled = !canReview;
  el('review').disabled = !canReview || !el('consent').checked;
  el('generate').disabled = !isReady;
  el('download').disabled = !isReady || !draft || !s?.rule?.uses.includes('export');
  el('preview').disabled = !isReady || !draft || !s?.rule?.uses.includes('preview');
  el('revoke').disabled = busy || !existing || locked || dirty;
  el('confirm').disabled = el('revoke').disabled;
  el('history').disabled = busy || !existing || dirty;
  if (!current) return;
  const phases = {draft:'待复核', reviewed:'已复核', queued:'已生成', preview:'已加入本地预览'};
  const phase = locked?'已撤销':dirty?'未保存':existing?(phases[current.status] || '待复核'):'新稿';
  setText('version',(existing?'v'+current.version+' · ':'')+phase);
  setText('sourceInfo',s ? [s.label, labels[s.rights] || '待核查', s.note].filter(Boolean).join(' · ') :
    '来源尚未列入许可清单，不能进入生成流程。');
  el('sourceDate').placeholder = s?.date ? '留空采用来源库记录 '+s.date : 'YYYY 或 YYYY-MM-DD';
  el('sourceList').value = s?.url || '';
  setText('stage',a ? a.id+' · '+a.stage+' · '+(stages[a.stage] || '待核')+'。这里只引用阶段。' :
    '未关联项目，不写入 1RWA。');
  const msg = locked ? '此稿件已撤销，不能再生成或导出。' :
    dirty || !existing ? '请先保存本版稿件。' :
    !sourceValid ? '使用范围须为允许本地演练，来源也须有相应许可。' :
    current.reviewed ? '已完成复核，可生成本地草稿。' :
    '请核对原文和授权后再确认复核。';
  setText('gate',msg);
}

async function run(fn) {
  if (busy) return;
  busy = true;
  invalidate();
  sync();
  try {
    await fn();
  } catch (err) {
    notice(err.message || '操作失败，请刷新后再试。',true);
  } finally {
    busy = false;
    sync();
  }
}

function showArticle(article) {
  dirty = false;
  invalidate();
  current = article || {id:'',version:0,category:'深度解读',rights:'review',asset_id:'',stage:'',reviewed:false};
  setOptions('picker',[
    ...(!current.version ? [['','新建文章']] : []),
    ...workspace.articles.map(a=>[a.id,a.id+' · '+a.title+' · v'+a.version])
  ]);
  el('picker').value = current.id;
  for (const [id,k] of Object.entries(names)) el(id).value = current[k] ?? '';
  if (el('sourceDate').value==='待核') el('sourceDate').value = '';
  // Unlisted references are left visibly unresolved instead of silently reassigned.
  if (current.asset_id && !selected()) {
    el('asset').add(new Option('未核实 · '+current.asset_id,current.asset_id));
    el('asset').value = current.asset_id;
  }
  if (!el('rights').value) el('rights').value = 'review';
  if (!el('category').value) el('category').value = '深度解读';
  notice(current.version ? '已载入 '+current.id+' 的第 '+current.version+' 版。' : '新稿请填写唯一文章编号，保存后可复核。');
  sync();
}

function init(id) {
  return run(()=>loadWorkspace(id));
}
async function loadWorkspace(id) {
  const data = await request('workspace');
  if (!data.csrf || !['articles','assets','sources'].every(k => Array.isArray(data[k]))) {
    throw new Error('未能取得完整工作区，请检查本地服务。');
  }
  workspace = data;
  const previous=el('ruleSource').value;
  setOptions('ruleSource',data.sources.map(s=>[s.url,s.label]));
  if (previous) el('ruleSource').value=previous;
  displayRule();
  setOptions('asset',[['','不关联项目'],...data.assets.map(x=>[x.id,x.id+' · '+x.name])]);
  setOptions('sourceList',[['','选择已登记来源或手动填写'],...data.sources.map(s=>[s.url,s.label+' · '+(labels[s.rights]||'待核查')])]);
  const match = data.articles.find(a=>a.id===id);
  showArticle(match || data.articles[0]);
  if (id && !match) notice('工作区中没有指定稿件，已回到稿件列表。',true);
}

function update(article,msg) {
  const n = workspace.articles.findIndex(a=>a.id===article.id);
  if (n<0) workspace.articles.unshift(article);
  else workspace.articles[n] = article;
  showArticle(article);
  notice(msg);
}

el('new').onclick = () => {
  if (!canDiscard()) return;
  showArticle(null);
  el('article').focus();
};
el('import').onchange = e => {
  const file = e.target.files[0];
  e.target.value = '';
  if (!file || !canDiscard()) return;
  run(async()=>{
    if (file.size > 128 * 1024) throw new Error('文件过大，请使用单篇原稿。');
    let a;
    try { a = JSON.parse(await file.text()); }
    catch { throw new Error('请使用 UTF-8 编码的 JSON 原稿。'); }
    const required = ['title','body','source','id','summary'];
    if (!a || typeof a!=='object' || a.version !== 0 ||
        required.some(k=>typeof a[k]!=='string' || !a[k].trim()) ||
        !a.id.startsWith('CD-') || !a.source.startsWith('https://') ||
        (a.source_date != null && (typeof a.source_date!=='string' || !/^[0-9]{4}(-[0-9]{2}-[0-9]{2})?$/.test(a.source_date))) ||
        !['深度解读','数据图解','项目观察'].includes(a.category) ||
        (a.asset_id && !workspace.assets.some(x=>x.id===a.asset_id))) {
      throw new Error('文件不是有效的新稿，请用采集器生成文章原稿。');
    }
    if (workspace.articles.some(x=>x.id===a.id.trim())) {
      throw new Error('文章编号已存在，请在稿件列表中选择原稿修订。');
    }
    showArticle(null);
    for (const [field,k] of Object.entries(names)) {
      if (typeof a[k]==='string') el(field).value = a[k];
    }
    el('rights').value = a.rights==='private' ? 'private' : 'review';
    dirty = true;
    notice('原稿已导入本地表单，尚未保存。请重新核查权限。');
  });
};
el('reload').onclick = () => { if (canDiscard()) init(current?.id); };
el('picker').onchange = () => {
  if (!canDiscard()) { el('picker').value = current.id; return; }
  showArticle(workspace.articles.find(a=>a.id===el('picker').value));
};
el('undo').onclick = () => { if (canDiscard()) showArticle(current.version ? current : null); };
window.addEventListener('beforeunload',e=>{
  if (!dirty) return;
  e.preventDefault();
  e.returnValue = true;
});

function edit(event) {
  if (event.target.id==='sourceList') el('source').value = el('sourceList').value;
  if (['sourceList','source'].includes(event.target.id)) el('sourceDate').value = '';
  dirty = true;
  invalidate();
  notice('本版有修改，尚未保存。');
  sync();
}
for (const control of controls) control.addEventListener(control.tagName==='SELECT'?'change':'input',edit);
el('consent').onchange = sync;
el('save').onclick = () => {
  if (!controls.every(c=>c.reportValidity())) return;
  const data = {version:current.version,stage:selected()?.stage || ''};
  for (const [id,k] of Object.entries(names)) data[k] = el(id).value.trim();
  if (!data.source_date) delete data.source_date;
  if (!data.id.startsWith('CD-')) {
    notice('请使用 CD- 开头的文章编号。',true); el('article').focus(); return;
  }
  if (data.asset_id && !data.stage) {
    notice('项目尚未核实，请更改项目或取消关联。',true); return;
  }
  run(async()=>{
    const {article} = await request('drafts',data);
    update(article,'已保存 v'+article.version+'，请复核本版内容。');
  });
};
el('review').onclick = () => {
  if (!el('consent').checked || dirty) return;
  run(async()=>{
    const {article} = await request('review',key());
    update(article,'本版已通过本地复核，可以生成待审稿。');
  });
};
el('revoke').onclick = () => { el('revokePanel').hidden = false; };
el('cancel').onclick = () => { el('revokePanel').hidden = true; };
el('confirm').onclick = () => {
  if (el('revokePanel').hidden) return;
  run(async()=>{
    const {article} = await request('revoke',key());
    update(article,'授权已撤销，待审输出已锁定。');
  });
};
el('generate').onclick = () => run(async()=>{
  const {packet} = await request('generate',key());
  if (current.status !== 'preview') current.status = 'queued';
  draft = packet;
  channel = 'site';
  paintOutput();
  notice('本地草稿已生成 · '+packet.event_id+'。'+(packet.rwa?'关联记录进入本地待审箱。':'未创建项目关联。'));
});
el('preview').onclick = () => {
  const last = draft;
  run(async()=>{
    const {article,preview_url} = await request('preview',key());
    update(article,'已加入本机读者预览。未对外发布。');
    const target = new URL(preview_url,location.origin);
    if (!['localhost','127.0.0.1','[::1]'].includes(target.hostname) ||
        !['http:','https:'].includes(target.protocol) || target.username || target.password) {
      throw new Error('已加入本机预览，请在本机读者站查看。');
    }
    el('openPreview').href = target.href;
    el('openPreview').hidden = false;
    draft = last;
    paintOutput();
  });
};
el('tabs').onclick = event=>{
  const btn = event.target.closest('button[data-out]');
  if (!btn) return;
  channel = btn.dataset.out;
  paintOutput();
};
el('download').onclick = () => {
  if (dirty || !draft || busy || blocked()) return;
  run(async()=>{
    const {packet}=await request('export',key());
    draft=packet;
    paintOutput();
    const blob = new Blob([JSON.stringify(packet,null,2)],{type:'application/json'});
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'CarbDesk_'+current.id+'_v'+current.version+'.json';
    document.body.append(a); a.click(); a.remove();
    setTimeout(()=>URL.revokeObjectURL(a.href),1500);
  });
};

el('history').onclick = () => {
  const panel = el('revisions');
  if (panel.childElementCount) { panel.replaceChildren(); return; }
  const before = current;
  el('history').disabled = true;
  request('history?id='+encodeURIComponent(current.id)).then(({articles})=>{
    if (current !== before || dirty || busy) return;
    panel.replaceChildren();
    for (const a of articles) {
      const detail = document.createElement('details');
      const title = document.createElement('summary');
      const text = document.createElement('div');
      title.textContent = 'v'+a.version+' · '+a.title;
      text.className = 'snapshot';
      text.textContent = [labels[a.rights] || '待核查',a.asset_id,a.source_date,a.source,a.summary,a.body].filter(Boolean).join('\n\n');
      detail.append(title,text); panel.append(detail);
    }
    if (!articles.length) setText('revisions','暂无记录。');
  }).catch(error=>{if (before===current && !dirty) notice(error.message,true);}).finally(sync);
};
const purposes = {manual:'人工摘录',preview:'本机展示',export:'草稿导出',bridge:'本机 1RWA',
  collection:'机器采集',commercial:'商业展示',ai:'AI',resale:'原始转售',distribution:'接口分发',marketing:'营销'};
const ruleSource = () => workspace?.sources.find(s=>s.url===el('ruleSource').value);
function displayRule() {
  const source = ruleSource(), rule = source?.rule;
  el('applyRule').disabled = el('withdrawRule').disabled = !rule || rule.status==='review';
  setText('ruleLog','');
  if (!rule) return;
  setText('ruleInfo','v'+rule.version+' · '+(labels[source.rights] || '停用')+' · '+source.note);
  el('expires').value = rule.expires?.slice(0,19) || '';
  el('reason').value = '';
  el('uses').replaceChildren(...Object.entries(purposes).map(([key,title])=>{
    const label=document.createElement('label'), box=document.createElement('input');
    box.type='checkbox'; box.value=key; box.checked=rule.uses.includes(key);
    label.append(box,title);
    return label;
  }));
}
el('ruleSource').onchange=displayRule;
el('ruleHistory').onclick=async()=>{
  try {
    const {history}=await request('sources');
    setText('ruleLog',history.filter(x=>x.url===el('ruleSource').value).map(x=>
      [x.at,'v'+x.version,labels[x.status],x.uses.map(k=>purposes[k]).join('、'),x.expires,x.reason].filter(Boolean).join(' · ')).join('\n'));
  } catch(e) {notice(e.message,true);}
};
async function saveRule(revoke) {
  if (busy || dirty) return notice('请先保存稿件修改。',true);
  const {url,version}=ruleSource().rule;
  const uses=[...el('uses').querySelectorAll(':checked')].map(x=>x.value);
  const time=el('expires').value;
  if (!el('expires').validity.valid) return el('expires').reportValidity();
  if (!window.confirm('确认变更此来源的所有关联稿件权限？')) return;
  await run(async()=>{
    await request('sources',{url,version,status:revoke?'revoked':'allowed',uses:revoke?[]:uses,
      expires:time ? time+(time.length===16?':00':'')+'Z' : null,reason:el('reason').value});
    await loadWorkspace(current.id);
    notice('来源授权已更新。');
  });
}
el('applyRule').onclick=()=>saveRule(false);
el('withdrawRule').onclick=()=>saveRule(true);

// Discard stale previews across tabs. The server checks every download separately.
async function revalidate() {
  if (!workspace || busy || !current) return;
  const before=workspace;
  try {
    const fresh=await request('workspace');
    if (before!==workspace || busy) return;
    const changed=JSON.stringify(fresh.sources)!==JSON.stringify(workspace.sources);
    const latest=fresh.articles.find(a=>a.id===current.id);
    if (changed || (latest && (latest.version!==current.version || latest.status==='revoked' && current.status!=='revoked'))) {
      invalidate();
      if (!dirty) await init(current.id);
      notice('授权或稿件版本已变化，请重新核对。',true);
    }
  } catch { if (!busy) invalidate(); }
}
setInterval(revalidate,5000);
window.addEventListener('pageshow',e=>{if(e.persisted) revalidate();});
init(new URLSearchParams(location.search).get('id'));
