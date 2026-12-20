'use strict';

(() => {
  const el = id => document.getElementById(id);
  const texts = ['id','name','stage','evidence','notes','currency'];
  const numbers = ['reported_quantity','verified_quantity','buy','sell','fees','annual_net','fixed_cost'];
  const rubric = [['权属',20],['现金流',20],['法律',15],['数据',15],['需求',10],['经济',10],['复制性',10]];
  const grades = rubric.map(([name,weight],index) => {
    const label = document.createElement('label');
    const field = document.createElement('input');
    field.type='number';
    field.min='0';field.max='100';field.step='any';field.placeholder='待核';
    field.id='score'+index;
    label.append(name+'（'+weight+'%）',field);
    el('scores').append(label);
    return field;
  });
  const fmt = new Intl.NumberFormat('zh-CN',{maximumFractionDigits:4});
  const form = el('lead');
  const notes = new Map();
  const receiptLabels = new Map([['pending','待审'],['accepted','已接收'],['rejected','已退回']]);
  let desk=null, current=null, busy=false, dirty=false;
  const clean = () => ({id:'',name:'',stage:'Potential',version:0,evidence:'',notes:'',currency:'',scores:rubric.map(()=>null)});
  const canLeave = () => !dirty || window.confirm('本次修改尚未保存，确认放弃？');
  function tell(message, error=false) {
    for(const key of ['notice','saveStatus']) {
      el(key).textContent=message;
      el(key).classList.toggle('error',error);
    }
  }
  function controls() {
    for(const node of form.elements) node.disabled=busy;
    for(const node of el('inbox').querySelectorAll('input,button')) node.disabled=busy;
    el('reload').disabled=busy;
    el('picker').disabled=el('carbon').disabled=el('new').disabled=busy || !desk;
    el('save').disabled=el('undo').disabled=busy || !dirty;
    el('version').textContent=(current?.version ? 'v'+current.version : '新建') + (dirty?' · 未保存':'');
    el('id').readOnly=Boolean(current?.version);
    const required=el('stage').value!=='Potential' || el('verified_quantity').value!=='' || grades.some(node=>node.value!=='');
    if(!required) el('evidence').setCustomValidity('');
    el('evidence').required=required;
    el('evidenceNote').textContent=required ? '确定阶段、填写已核数量或给分时，须附凭据说明。' : '候选阶段可暂缺证据，尚未核实的事实请记为待核。';
  }
  function calculations() {
    const r=current?.result;
    const get = (key,suffix) => dirty ? '修改后请重新保存' : Number.isFinite(r?.[key]) ?
      fmt.format(r[key])+suffix : '资料不足';
    el('margin').textContent=get('margin',current.currency?' '+current.currency:'');
    el('score').textContent=!dirty && (current.scores?.[0]===0 || current.scores?.[2]===0) ? '权属或法律项为零，暂停评分' : get('score',' / 100');
    el('payback').textContent=!dirty && Number.isFinite(current.annual_net) && current.annual_net<=0 ?
      '每年净改善不为正' : get('payback',' 年');
  }
  function list(target, items, emptyText, format, decorate) {
    const root=el(target);
    root.replaceChildren();
    if(!items.length) root.textContent=emptyText;
    for(const x of items) {
      const [heading, value] = format(x);
      const row=document.createElement('div');
      row.className='ev';
      const label=document.createElement('strong');
      const description=document.createElement('div');
      description.className='src';
      label.textContent=heading;
      description.textContent=value;
      if(decorate) decorate(description,x);
      row.append(label,description);
      root.append(row);
    }
  }
  function receiptMessage(message,error=false) {
    const output=el('receiptStatus');
    output.textContent=message;
    output.classList.toggle('error',error);
  }
  function receiptControls(container,x) {
    if(x.receipt_status!=='pending') {
      const meta=document.createElement('p');
      meta.textContent=[x.receipt_at,x.receipt_note].filter(Boolean).join('　·　');
      container.append(meta);
      return;
    }
    const label=document.createElement('label');
    label.textContent='回执备注（选填）';
    const input=document.createElement('input');
    input.maxLength=240;
    input.autocomplete='off';
    input.value=notes.get(x.event_id) || '';
    input.addEventListener('input',()=>notes.set(x.event_id,input.value));
    label.append(input);
    const actions=document.createElement('div');
    actions.className='actions';
    for(const [status,title] of [['accepted','模拟接收'],['rejected','模拟退回']]) {
      const button=document.createElement('button');
      button.type='button';
      button.textContent=title;
      if(status==='rejected') button.className='ghost';
      button.addEventListener('click',()=>work(async()=>{
        receiptMessage('正在核对本机回执…');
        let problem;
        try {
          await request('1rwa/receipt',{event_id:x.event_id,status,note:input.value.trim()});
        } catch(error) {problem=error.message;}
        try {
          await loadDesk();
        } catch {
          actions.replaceChildren();
          receiptMessage('无法核对回执，请刷新工作区确认结果。',true);
          return;
        }
        const updated=desk.inbox.find(item=>item.event_id===x.event_id);
        if(updated?.receipt_status===status && updated.receipt_note===input.value.trim()) {
          receiptMessage(x.event_id+'　·　本机回执'+receiptLabels.get(status)+'。');
        } else {
          receiptMessage(problem || '事件已变化，请核对当前待审箱。',true);
        }
      }));
      actions.append(button);
    }
    container.append(label,actions);
  }
  function timeline() {
    const pending=new Set(desk.inbox.filter(x=>x.receipt_status==='pending').map(x=>x.event_id));
    for(const key of notes.keys()) if(!pending.has(key)) notes.delete(key);
    receiptMessage('');
    list('inbox',desk.inbox,'暂无关联事件。',x=>[
      receiptLabels.get(x.receipt_status) || '回执待核',
      x.stage+'　·　'+x.article_id+'　↔　'+x.asset_id+'　·　v'+x.version+'　/　'+x.event_id
    ],receiptControls);
    list('log',desk.log,'暂无操作记录。',x=>[
      x.action,[x.ts,x.ref,x.v!=null?'v'+x.v:''].filter(Boolean).join('　·　')
    ]);
  }
  function select(record) {
    current=record || clean();
    dirty=false;
    form.hidden=false;
    const options=desk.leads.map(item=>new Option(item.name+'　/　'+item.id+' · v'+item.version,item.id));
    el('picker').replaceChildren(new Option('新建线索',''),...options);
    el('picker').value=current.id;
    for(const key of texts.concat(numbers)) {
      el(key).value=current[key] ?? '';
      el(key).setCustomValidity('');
    }
    grades.forEach((node,i)=>{node.value=current.scores?.[i] ?? '';});
    controls();calculations();
    tell(current.version?'已载入本地记录。':'新增线索时，未知的数字请留空。');
  }
  function numeric(node) {
    if(node.value==='') return null;
    const n=node.valueAsNumber;
    if(!Number.isFinite(n)) throw Error('请输入有效数字。');
    return n;
  }
  function inputs() {
    const record={version:current.version};
    for (const key of texts) record[key]=el(key).value.trim();
    for (const key of numbers) record[key]=numeric(el(key));
    record.scores=grades.map(numeric);
    return record;
  }
  async function request(path,record) {
    const opts={cache:'no-store',mode:'same-origin',redirect:'error'};
    if(record) {
      opts.method='POST';
      opts.headers={'Content-Type':'application/json','X-CarbDesk-Token':desk.csrf};
      opts.body=JSON.stringify(record);
    }
    const res=await fetch('/api/'+path,opts);
    const data=await res.json().catch(()=>null);
    if(!res.ok || !data || data.error) throw Error(data?.error || '本地服务读取失败。');
    return data;
  }
  async function loadDesk() {
    const data=await request('desk');
    if(!data.csrf || ![data.leads,data.inbox,data.log].every(Array.isArray)) throw Error('研究台数据不完整，请重试。');
    desk=data;
    timeline();
  }
  async function work(fn) {
    if(busy) return;
    busy=true;controls();
    try {await fn();} catch(error) {tell(error.message,true);}
    finally {busy=false;controls();}
  }
  function refresh() {
    if(!canLeave()) return;
    work(async()=>{
      const id=current?.id;
      await loadDesk();
      select(desk.leads.find(x=>x.id===id) || desk.leads[0]);
    });
  }
  form.addEventListener('input',event=>{
    event.target.setCustomValidity('');
    dirty=true;controls();calculations();
    tell('已修改，保存后重新计算。');
  });
  form.addEventListener('submit',ev=>{
    ev.preventDefault();
    if(!dirty || busy) return;
    for(const field of form.querySelectorAll('[required]')) {
      if(!field.value.trim()) {
        field.setCustomValidity('请补充此项内容。');field.reportValidity();return;
      }
    }
    work(async()=>{
      const record=inputs();
      if(!record.version && desk.leads.some(x=>x.id===record.id)) throw Error('编号已存在，请选择已有线索。');
      const reply=await request('research',record);
      if(!reply.lead?.version || reply.lead.id!==record.id) throw Error('未确认保存结果，请刷新核对。');
      desk.leads=[reply.lead,...desk.leads.filter(x=>x.id!==reply.lead.id)];
      select(reply.lead);
      tell('已保存并重新测算，版本 v'+current.version+'。');
      try {
        await loadDesk();
        if(desk.leads.some(x=>x.id===current.id && x.version!==current.version)) tell('已有更新版本，请刷新后核对。',true);
      } catch {
        tell('已保存到 v'+current.version+'。待审箱和记录尚未更新，请刷新。',true);
      }
    });
  });
  el('picker').addEventListener('change',()=>{
    if(!canLeave()) {el('picker').value=current.id;return;}
    select(desk.leads.find(x=>x.id===el('picker').value));
  });
  el('new').addEventListener('click',()=>{if(canLeave()){select();el('id').focus();}});
  el('carbon').addEventListener('click',()=>{
    if(!canLeave()) return;
    select();
    el('name').value='新加坡碳项目 · 待核';
    el('notes').value=[
      '01 标的究竟是碳信用、排放配额、未来减排量还是合同权利？',
      '02 登记标准、签发年份、项目编号、序列号范围和注销状态须分别查证。',
      '03 哪个主体持有？核对转让授权、排他性、质押和重复出售风险。',
      '04 上游 MOU、正式采购合同、付款与交割分别进展到哪一步？',
      '05 下游意向与正式买单各覆盖多少吨？核对币种、单价、付款及违约安排。',
      '06 补齐登记、核证、结算、法务、融资、税费和运营成本，避免重复扣除。',
      '07 待律师预审交易权利、拟议融资结构、许可、投资者限制与披露边界。',
      '08 分开记录内部研究权限、媒体使用权限与对外接口授权。'
    ].join('\n');
    dirty=true;
    controls();calculations();
    tell('请填写内部编号。团队口述吨数只填“口述数量”，价格与凭据待确认后再填。');
    el('id').focus();
  });
  el('undo').addEventListener('click',()=>{if(canLeave())select(current);});
  async function recheckEvents() {
    if (!desk || busy) return;
    const previous=desk;
    let events;
    try { events=(await request('1rwa/events')).events; }
    catch { events=[]; }
    if (!busy && previous===desk && JSON.stringify(events)!==JSON.stringify(desk.inbox)) {
      desk.inbox=events;
      timeline();
    }
  }
  setInterval(recheckEvents,5000);
  window.addEventListener('pageshow',e=>{if(e.persisted) recheckEvents();});
  el('reload').addEventListener('click',refresh);
  window.addEventListener('beforeunload',event=>{
    if(dirty) {event.preventDefault();event.returnValue='';}
  });
  refresh();
})();
