/* Local editorial preview. No persistence, publication, or registry operations. */
function makePacket(input) {
  const reject = reason => ({ ok: false, reason });
  if (!input || typeof input !== 'object' || Array.isArray(input)) {
    return reject('缺少稿件，请先填写完整资料。');
  }
  const { rights, reviewed, article_id, asset_id, stage, version } = input;
  if (rights === 'private') return reject('内部资料禁止生成对外稿件和项目关联。');
  if (rights !== 'allowed') return reject('资料使用权限尚未确认，请先核对许可范围。');
  if (reviewed !== true) return reject('原稿和来源尚未复核，暂不生成草稿。');

  const clean = value => typeof value === 'string' ? value.trim() : '';
  const title = clean(input.title);
  const body = clean(input.body);
  const source = clean(input.source);
  if (!title) return reject('请补充文章标题。');
  if (!body) return reject('请补充文章正文。');
  if (!source) return reject('缺少出处，请填写原始来源的 HTTPS 链接。');
  if (/[\s\\\u0000-\u001f\u007f]/u.test(source) ||
      !/^https:\/\/[^/?#@]+(?:[/?#]|$)/i.test(source)) {
    return reject('请使用完整的 HTTPS 来源链接，不能包含空格或账号信息。');
  }
  let url;
  try { url = new URL(source); }
  catch { return reject('无法识别来源网址，请核对域名和 HTTPS 链接。'); }
  if (url.protocol !== 'https:' || !url.hostname || url.username || url.password) {
    return reject('请核实来源域名，链接不得携带登录凭据。');
  }
  const validID = (v, prefix) => typeof v === 'string' && v.startsWith(prefix) &&
    /^[a-zA-Z0-9]+(?:[-_][a-zA-Z0-9]+)*$/.test(v.slice(prefix.length));
  if (!validID(article_id, 'CD-')) return reject('文章编号须以 CD- 开头，后接有效编号。');
  if (!validID(asset_id, 'RW-')) return reject('项目编号须以 RW- 开头，后接有效编号。');
  if (!['Potential', 'Exploring', 'Pipeline', 'Announced', 'Tokenized', 'Markets'].includes(stage)) {
    return reject('请选择有效的项目阶段。');
  }
  if (!Number.isSafeInteger(version) || version < 1) return reject('稿件版本须为正整数。');

  const event_id = article_id + ':' + asset_id + ':v' + version;
  const original_source = source + (url.origin === 'https://data.gov.sg'
    ? '\nSingapore Open Data Licence v1.0 · https://data.gov.sg/open-data-licence'
    : '');
  const credit = '来源 · ' + original_source;
  const clip = (value, max) => {
    const chars = Array.from(value.replace(/\s+/gu, ' '));
    return chars.length > max ? chars.slice(0, max - 1).join('') + '…' : chars.join('');
  };
  const first = body.replace(/\s+/gu, ' ').match(/^[^。！？!?]+[。！？!?]?/u);
  const brief = clip(first ? first[0] : body, 66);
  const site = ['【官网待审稿】', title, body, credit].join('\n\n');
  const community = ['【社群待审稿】' + clip(title, 42), clip(body, 122), credit].join('\n');
  const weekly = ['【周报待审稿】' + brief + (/[。！？!?…]$/u.test(brief) ? '' : '。'), credit].join('\n');
  const rwa = {
    event_id, asset_id, article_id, stage, source, version,
    action: 'preview_link_only', apply_stage: false, include_in_aum: false,
    auto_publish: false
  };
  return { ok: true, packet: {
    event_id, original_source, status: 'draft', auto_publish: false,
    site, community, weekly, rwa
  }};
}
