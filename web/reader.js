'use strict';

// The reader consumes the allowlisted public projection exclusively.
(() => {
  const $ = selector => document.querySelector(selector);
  let data = null;
  let loadId = 0;
  const stages = new Map([
    ['Potential', ['研究候选', '独立研究假设，不能推定资产方有发行意向。']],
    ['Exploring', ['确认探索', '资产方已确认在研究代币化。']],
    ['Pipeline', ['实质筹备', '尽调、委托或结构设计已有可核实的材料。']],
    ['Announced', ['正式公告', '项目方公布计划，发行结果尚待核实。']],
    ['Tokenized', ['已发行', '已有发行证据，链上余额和流动性另核。']],
    ['Markets', ['市场表现', '单独记录交易场所、成交口径与数据时点。']]
  ]);
  const entities = {'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'};
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => entities[c]);
  const validId = id => typeof id === 'string' && /^[A-Za-z0-9_-]+$/.test(id);
  const linkFor = (type, id) => '#' + type + '/' + encodeURIComponent(id);
  const articleURL = a => linkFor('article', a.id);
  const assetURL = a => linkFor('asset', a.id);
  const articleById = id => data.articles.find(a => a.id === id);
  const assetById = id => data.assets.find(a => a.id === id);
  const stageText = s => stages.has(s) ? s + ' · ' + stages.get(s)[0] : '阶段待核';
  const sourceSG = 'https://data.gov.sg/datasets/d_1b8dcef6bf32ece26deca60e59d99f71/view';
  const sourceHK = 'https://www.hkma.gov.hk/eng/news-and-media/press-releases/2024/02/20240207-6';
  const licence = 'https://data.gov.sg/open-data-licence';
  const canShowHK = a => a?.id === 'CD-HK24' && a.source === sourceHK;
  const canShowSG = a => a?.id === 'CD-SG23' && a.source === sourceSG;

  function external(rawURL, label) {
    let url;
    try { url = new URL(rawURL); } catch { return '来源待核'; }
    if (url.protocol !== 'https:' || url.username || url.password) return '来源待核';
    return '<a class="textlink" href="' + esc(url.href) + '" target="_blank" rel="noopener noreferrer">' + esc(label) + ' ↗</a>';
  }

  // The URL argument is always a local hash constructed from an internal route and a validated ID.
  const jump = (url,label) => '<a class="btn" href="' + esc(url) + '">' + esc(label) + '　→</a>';
  const inline = (url,label) => '<a class="textlink" href="' + esc(url) + '">' + esc(label) + '</a>';
  const lead = (tag,title,intro) => '<div class="seg"><div class="cap">' + esc(tag) + '</div><h1>' + esc(title) + '</h1><p class="intro">' + esc(intro) + '</p></div>';
  const line = (label,content) => '<div class="ev"><strong>' + esc(label) + '</strong><div>' + content + '</div></div>';
  const empty = txt => '<p class="note">' + esc(txt) + '</p>';
  const fictional = a => a?.fictional ? ' · 虚构算例' : '';
  const stageGuide = () => '<details class="scope"><summary>六个阶段的证据要求</summary>' +
    Array.from(stages, ([key, value]) => line(key, esc(value[0] + '　' + value[1]))).join('') +
    '<p>可能跳过阶段，也可能延期或取消。研究候选与已发行档案分开展示，不相加。</p></details>';
  function articleTag(a) {
    return [a.category || '研究', a.source_date || '', a.id].filter(Boolean).join('　/　') + fictional(assetById(a.asset_id));
  }
  function listing(rows, isAsset = false) {
    if (!rows.length) return empty('暂无匹配记录。可清空关键词或切换筛选条件。');
    return rows.map((r,i) => {
      const href = isAsset ? assetURL(r) : articleURL(r);
      const label = isAsset ? stageText(r.stage) + fictional(r) + '　/　' + r.id : articleTag(r);
      return '<a class="entry" href="' + esc(href) + '"><em>' + String(i + 1).padStart(2,'0') +
        '</em><div><span class="cap">' + esc(label) + '</span><h3>' + esc(isAsset ? r.name : r.title) +
        '</h3><p>' + esc(r.summary) + '</p></div><span aria-hidden="true">↗</span></a>';
    }).join('');
  }

  function bond(a) {
    if (!canShowHK(a)) return '';
    const pattern = Array.from({length:54}, (_,i) =>
      '<ellipse cx="475" cy="126" rx="192" ry="71" transform="rotate(' + (i * 180 / 54) + ' 475 126)"/>').join('');
    const prices = [['HKD','3.800%'],['RMB','2.900%'],['USD','4.749%'],['EUR','3.647%']];
    return '<div class="bond"><svg viewBox="0 0 560 360" preserveAspectRatio="xMaxYMid slice" aria-hidden="true">' +
      '<g fill="none" stroke="#abd380" stroke-width="0.8" opacity=".51">' + pattern + '</g></svg>' +
      '<div class="row"><span>HK　/　DIGITAL GREEN BONDS</span><span>2024</span></div>' +
      '<div><div class="micro">发售规模约合</div><div class="nums">60 <small>亿港元</small></div></div>' +
      '<div><div class="micro">两年期　·　各币种发行定价</div><div class="price">' +
      prices.map(([k,v]) => '<div><span>' + k + '</span><b>' + v + '</b></div>').join('') +
      '</div></div></div><div class="src">历史案例　·　2024.02.07　/　' + external(a.source,'香港金管局公告') + '</div>';
  }

  function chart(a) {
    if (!canShowSG(a)) return '';
    const rows = [['工业',47.3],['电力',38.7],['交通运输',11.7]];
    return '<div class="chart"><h3>新加坡各行业直接排放占比</h3>' +
      '<div class="by">2023　/　Primary Emissions · 三个行业节选</div>' +
      rows.map(([label,val]) => '<div class="bar"><span>' + label +
        '</span><svg aria-hidden="true" width="100%" height="12"><rect width="100%" height="12" fill="#d1decc"/>' +
        '<rect width="' + (val * 2) + '%" height="12" fill="#08735a"/></svg><b>' + val + '%</b></div>').join('') +
      '<div class="by">柱长刻度 0–50%　·　不代表碳信用库存</div><div class="src">数据来源　' +
      external(a.source,'新加坡统计局') + '<br>Greenhouse Gas Emissions By Sector, Annual' +
      '<br>2026.12.20 取自 data.gov.sg，中文节选与重绘。<br>' + external(licence,'Singapore Open Data Licence v1.0') + '</div></div>';
  }

  function home() {
    const top = articleById('CD-HK24') || data.articles[0];
    const secondary = data.articles.filter(a => a !== top);
    const stats = articleById('CD-SG23');
    const chartHTML = chart(stats);
    const hero = top ? '<section class="hero"><div><div class="cap">' + esc(articleTag(top)) + '</div><h1>' + esc(top.title) +
      '</h1><p class="intro">' + esc(top.summary) + '</p>' + jump(articleURL(top),'阅读专题') +
      '</div><div>' + (bond(top) || chart(top) || '<div class="split"><h2>从来源查到项目</h2><p>查阅时间线及尚未核实的条件。</p><div class="ref">' +
        jump('#watch','查看项目观察') + '</div></div>') + '</div></section>' :
      lead('CarbDesk','碳市场与能源金融研究','暂无可展示的报道。');
    const articles = secondary.length ? '<section><div class="titleline"><h2>专题精选</h2>' +
      inline('#research','全部解读 →') + '</div>' + listing(secondary.slice(0,4)) + '</section>' : '';
    const side = chartHTML && stats !== top ? '<aside><div class="titleline"><h2>读一张图</h2>' +
      inline(articleURL(stats),'查看解读 →') + '</div>' + chartHTML + '</aside>' : '';
    return hero + (articles && side ? '<div class="newsgrid">' + articles + side + '</div>' : articles + side) +
      '<div class="band"><div><h2>在发行前，先看证据</h2><p>查阅项目进展、尚缺的材料和可验证的原始记录。</p></div>' +
      jump('#watch','项目观察') + '</div>';
  }
  function article(a) {
    const asset = assetById(a.asset_id);
    const content = String(a.body || '').trim().split(/\n\s*\n/).map(p => '<p>' + esc(p).replace(/\n/g,'<br>') + '</p>').join('');
    const archive = asset ? '<div class="aside"><div class="mini">' + esc(a.id) + '　↔　' + esc(asset.id) +
      '</div><h3>' + esc(asset.name) + '</h3><p>' + esc(stageText(asset.stage)) + '</p>' +
      jump(assetURL(asset),asset.fictional ? '打开 1RWA 情景测算' : '查看 1RWA 档案') + '</div>' : '';
    const source = a.source && !asset?.fictional && !canShowSG(a) && !canShowHK(a) ?
      '<div class="ref">' + external(a.source,'原始资料') + '</div>' : '';
    return '<article class="read">' + lead(articleTag(a),a.title,a.summary) +
      (asset?.fictional ? '<div class="scope">这是方法演示，没有真实发行计划。</div>' : '') +
      bond(a) + chart(a) + content + source + archive +
      '<div class="actions"><span class="by">' + esc(a.id) + ' · v' + esc(a.version) + '</span>' +
      inline('#method','核对来源与更正说明') + '</div></article>';
  }

  function browse(assets, archive = false) {
    const rows = assets ? data.assets : data.articles;
    const top = assets ? lead(archive ? '1RWA　/　资产档案' : 'WATCHLIST　/　项目观察',
      archive ? '按项目查看证据时间线' : '哪些项目正走向发行？',
      '从研究假设到市场表现，逐项区分资料来源与核实范围。虚构记录只用于演示。') :
      lead('ANALYSIS　/　深度解读','碳市场与能源金融专题','按主题、文章编号或关键词查找资料。');
    const options = assets ? Array.from(stages.keys()) : Array.from(new Set(rows.map(r => r.category).filter(Boolean)));
    const buttons = ['',...options].map((v,i) => '<button type="button" class="' + (i?'ghost':'') + '" data-filter="' +
      esc(v) + '" aria-pressed="' + (!i) + '">' + (i ? esc(assets ? stageText(v) : v) : '全部') + '</button>').join('');
    return top + '<label>搜索' + (assets ? '项目' : '文章') +
      '<input id="search" type="search" maxlength="100" placeholder="请输入名称、分类或编号" autocomplete="off"></label>' +
      '<div class="tabrail" role="group" aria-label="筛选">' + buttons +
      '</div><div id="results" aria-live="polite">' + listing(rows, assets) + '</div>' + (assets ? stageGuide() : '');
  }

  function wireFilters(assets) {
    const input = $('#search');
    let filter = '';
    const buttons = document.querySelectorAll('[data-filter]');
    function apply() {
      const text = input.value.trim().toLowerCase();
      const rows = (assets ? data.assets : data.articles).filter(r => {
        if (filter && (assets ? r.stage : r.category) !== filter) return false;
        const fields = [r.id, r.name, r.title, r.category, r.summary, r.body, r.asset_id, stageText(r.stage)];
        return fields.join(' ').toLowerCase().includes(text);
      });
      $('#results').innerHTML = listing(rows,assets);
      buttons.forEach(b => {
        const selected = b.dataset.filter === filter;
        b.classList.toggle('ghost',!selected);
        b.setAttribute('aria-pressed',String(selected));
      });
    }
    buttons.forEach(b => b.addEventListener('click',() => {filter=b.dataset.filter;apply();}));
    input.addEventListener('input',apply);
  }

  function calculator() {
    return '<section class="split"><h3>增量成本回收期</h3>' +
      '<p class="hint">虚构场景。与常规方案相比，输入同币种、同期间的金额。数字只在本页计算。</p>' +
      '<label>一次性新增成本<input id="cost" type="number" min="0" step="any" placeholder="请输入金额"></label>' +
      '<label>每年新增收益或节约的成本<input id="gain" type="number" min="0" step="any" placeholder="请输入金额"></label>' +
      '<label>每年新增运营成本<input id="run" type="number" min="0" step="any" placeholder="请输入金额"></label>' +
      '<div class="actions"><button type="button" id="example">试用虚构数字</button><button type="button" class="ghost" id="clear">清空</button></div>' +
      '<div aria-live="polite"><p id="payback" class="result">等待三项数据</p><div id="scenarios"></div></div>' +
      '<p class="hint">一次性成本 ÷ 每年净改善。仅改变新增收益，保持成本不变。假设现金流每年相同，忽略折现、税费、违约和期限限制。结果不构成定价或收益承诺。</p></section>';
  }
  function wireCalculator() {
    const fields = ['#cost','#gain','#run'].map($);
    const out = $('#payback');
    const rows = $('#scenarios');
    const fmt = new Intl.NumberFormat('zh-CN',{maximumFractionDigits:2});
    function calculate() {
      rows.replaceChildren();
      const values = fields.map(f => f.valueAsNumber);
      if (fields.some(f => !f.value)) {out.textContent='等待三项数据';return;}
      if (!values.every(v => Number.isFinite(v) && v >= 0 && v <= 1e15)) {
        out.textContent='请输入 0 到 10¹⁵ 之间的金额';return;
      }
      const [cost,gain,run] = values;
      const years = net => {
        if (net <= 0) return '每年净改善不为正';
        if (!cost) return '无一次性成本';
        const period = cost/net;
        if (!Number.isFinite(period) || period>1e9) return '超出有效测算范围';
        return period < 0.01 ? '少于 0.01 年' : '约 ' + period.toFixed(2) + ' 年';
      };
      out.textContent=years(gain-run);
      rows.innerHTML = [[0.8,'收益减少 20%'],[1,'基准情景'],[1.2,'收益增加 20%']].map(([factor,label]) => {
        const net = gain*factor-run;
        return line(label, '每年净改善 ' + esc(fmt.format(net)) + '<br>' + esc(years(net)));
      }).join('');
    }
    fields.forEach(f => f.addEventListener('input',calculate));
    $('#example').addEventListener('click',() => {fields.forEach((f,i)=>{f.value=[10000,7000,2000][i];});calculate();});
    $('#clear').addEventListener('click',() => {fields.forEach(f=>{f.value='';});calculate();});
  }
  function asset(a) {
    const links = data.articles.filter(item => item.asset_id === a.id);
    const evidence = Array.isArray(a.evidence) ? a.evidence.filter(Boolean).slice().sort((x,y)=>String(x.date).localeCompare(String(y.date))) : [];
    const missing = Array.isArray(a.missing) ? a.missing.filter(Boolean) : [];
    const dates = evidence.map(e => '<div class="space"><div class="cap">' + esc(e.date) +
      '</div><p>' + esc(e.label) + '</p>' + (e.url ? external(e.url,'查看证据') : '') + '</div>').join('');
    const related = links.length ? links.map(r => '<p>' + inline(articleURL(r),r.id + '　' + r.title + ' →') + '</p>').join('') : '暂无相关报道';
    return lead('1RWA　/　' + a.id + fictional(a),a.name,a.summary) +
      '<div class="actions">' + inline('#watch','← 返回项目观察') + inline('#archive','全部档案') + '</div>' +
      '<div class="grid space"><section>' + line('项目编号',esc(a.id)) +
      line('研究阶段',esc(stageText(a.stage))) + line('资产类别',esc(a.category)) +
      line('尚待核实',missing.length ? missing.map(esc).join('、') : '尚无补充记录') +
      line('统计处理','本地档案不计入实时市值、成交额或融资规模。') +
      line('关联文章',related) + stageGuide() + '</section><div>' +
      (a.fictional ? calculator() : '') + '<section class="' + (a.fictional ? 'space' : 'split') +
      '"><h3>证据时间线</h3>' + (dates || empty('尚无可展示的原始资料。')) + '</section></div></div>';
  }
  function weekly() {
    return '<article class="read">' + lead('周报样刊　/　' + (data.as_of || '本地预览'),'本期研究摘要',
      '精选本地可查看的解读。历史数据采用原始资料日期，样刊未对外发送。') +
      listing(data.articles.slice(0,7)) + '<div class="aside"><h3>下期研究问题</h3>' +
      '<p>拿到碳项目登记号后，还需要哪些材料才能确认可交付量？</p></div></article>';
  }
  function method() {
    return '<article class="read">' + lead('研究原则','让读者查得到依据','查看每篇文章的来源与资料日期，区分可核查事实、独立判断与假设。') +
      line('来源与授权','逐项核对原始资料、可用范围、公开展示及转发许可。仅在你点击外部原文时跳转至资料网站。') +
      line('提出更正','请记下文章编号、版本、待核的具体表述和原始证据链接，交给项目负责人复核。此预览不收集个人资料。') +
      line('修订记录','更正时注明版本、日期和证据。尚未核实的变更不纳入已发行统计。') +
      line('利益关系','项目合作、赞助和独立研究应分别标注。研究假设不能替代发行人声明。') +
      stageGuide() + '</article>';
  }
  const missingPage = () => lead('CARBDESK','当前记录不可用','这条记录可能已撤下，或暂未对读者开放。') + jump('#home','返回首页');
  function render() {
    const [route,id] = (location.hash.slice(1) || 'home').split('/');
    const main = $('#page');
    switch(route) {
      case 'home': main.innerHTML=home();break;
      case 'weekly': main.innerHTML=weekly();break;
      case 'method': main.innerHTML=method();break;
      case 'watch':
      case 'archive':
      case 'research': {
        const showAssets = route !== 'research';
        main.innerHTML=browse(showAssets,route==='archive');wireFilters(showAssets);break;
      }
      case 'article': {
        const a=articleById(id);
        main.innerHTML=a ? article(a) : missingPage();break;
      }
      case 'asset': {
        const a=assetById(id);
        main.innerHTML=a ? asset(a) : missingPage();
        if (a?.fictional) wireCalculator();break;
      }
      default: main.innerHTML=missingPage();
    }
    const current = route==='asset' || route==='archive' ? 'watch' : route==='article'?'research':route;
    document.querySelectorAll('.nav a').forEach(a=>{
      const active=a.hash==='#'+current;
      a.classList.toggle('on',active);
      if (active) a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');
    });
    document.title=($('#page h1')?.textContent || '碳市场与能源金融研究') + ' · CarbDesk × 1RWA';
    window.scrollTo(0,0);
    main.focus({preventScroll:true});
  }
  async function refresh(background=false) {
    const seq=++loadId;
    const main=$('#page');
    if (!background) {
      data=null;
      $('#asof').textContent='';
      main.textContent='正在加载本地资料…';
    }
    try {
      const response=await fetch('/api/public',{cache:'no-store',credentials:'omit',mode:'same-origin',redirect:'error'});
      if (!response.ok) throw Error();
      const payload=await response.json();
      if(seq!==loadId) return;
      if (!Array.isArray(payload.articles) || !Array.isArray(payload.assets)) throw Error();
      const next={
        as_of: String(payload.as_of || ''),
        articles: payload.articles.filter(a=>a&&validId(a.id)),
        assets: payload.assets.filter(a=>a&&validId(a.id))
      };
      if(background && JSON.stringify(data)===JSON.stringify(next)) return;
      data=next;
      $('#asof').textContent = data.as_of ? '资料截至 ' + data.as_of : '';
      render();
    } catch {
      if(seq!==loadId) return;
      data=null;
      document.title='CarbDesk';
      main.innerHTML=empty('暂时无法读取资料，请确认本地服务已启动。')+'<button id="retry" type="button">重新读取</button>';
      $('#retry').addEventListener('click',refresh);
    }
  }
  if(location.protocol!=='file:') setInterval(()=>{if(data) refresh(true);},5000);
  window.addEventListener('hashchange',()=>refresh());
  window.addEventListener('pageshow',e=>{if(e.persisted) refresh();});
  refresh();
})();
