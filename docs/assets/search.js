'use strict';
(async function () {
  const en = prefs.en,
    off = prefs.off;
  const all = (sel) => Array.from(document.querySelectorAll(sel));
  const ent = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
  const h = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ent[c]);
  const sym = (name) =>
    '<svg aria-hidden="true" viewBox="0 0 24 24" class="i">' + prefs.icons[name] + '</svg>';
  const text = (v) => (en ? prefs.lex[v] || v : v);
  const fmt = (n) => n.toLocaleString('en-US');
  function out(url, label, cls = '', external = true) {
    if (!url) return '';
    return (
      '<a rel="noopener noreferrer" target="_blank" class="' +
      cls +
      '" href="' +
      h(url) +
      '">' +
      h(label) +
      (external ? sym('out') : '') +
      '</a>'
    );
  }
  let lib = prefs.library;
  if (!lib) {
    try {
      const resp = await fetch(prefs.root + 'data/library.json?v=2', { credentials: 'omit' });
      if (!resp.ok) throw Error('catalogue');
      lib = await resp.json();
    } catch {
      el('context').textContent = t(
        '检索索引暂时无法加载。下方的论文与主题目录仍可直接访问。',
        'Search data could not load. You can still browse the links below or use the topic index.',
      );
      el('context').hidden = false;
      el('context').append(
        ' ',
        Object.assign(document.createElement('a'), {
          href: prefs.home + 'topics/',
          textContent: t('主题目录', 'All topics'),
        }),
      );
      for (const n of all('#q,.quick button,.views button,#download,#sort,#openSaved')) n.disabled = true;
      return;
    }
  }
  const { meta: m, papers: rows } = lib;
  const topics = en ? m.eng : m.topics;
  const authors = (x) => (x.by.length ? x.by : x.namecheck?.length ? x.namecheck : x.pa);
  const source = (x) =>
    x.by.length
      ? t('会议署名', 'Conference authors')
      : x.namecheck?.length
        ? '会议截图署名'
        : x.pa.length
          ? t('预印本署名', 'Preprint authors')
          : t('暂未核到作者名单', 'Author list not verified');
  const status = (x) =>
    x.status === 'Accept'
      ? t('录用', 'Accepted')
      : x.status === 'Conditional Accept'
        ? t('条件录用', 'Conditional accept')
        : x.status;
  const norm = (x) =>
    String(x)
      .normalize('NFKD')
      .toLowerCase()
      .replace(/[\u0300-\u036f]/g, '')
      .replace(/[^\p{L}\p{N}]+/gu, ' ')
      .replace(/\s+/g, ' ')
      .trim();
  const table = {
    R: '拒绝 拒答 refusal alignment 安全对齐',
    J: '越狱 jailbreak',
    S: '护栏 评测 安全测试 safeguard guardrails',
    A: 'agent agentic 工具调用 智能体',
    P: '提示词注入 prompt injection 间接提示注入',
    V: '物理安全 具身',
    C: '欺骗 失控 监督 oversight',
    T: '奖励黑客 奖励投机 reward hacking',
    M: '滥用 风险 misuse',
    B: 'poisoning 后门 投毒',
    D: 'privacy 隐私 泄露 泄漏',
    U: 'unlearning 遗忘 机器遗忘',
    W: 'watermark 水印 版权',
    F: '公平 偏见 偏差',
    H: '幻觉 hallucination',
    E: '价值对齐 价值观',
    Y: '迎合 谄媚 误导',
  };
  function fields(x) {
    const code = x.code.slice(1);
    const parts = [
      x.code,
      code,
      String(Number(code)),
      x.id,
      x.preprint,
      x.prepo,
      x.doi,
      ...(x.subjects || []),
      x.venue,
      x.venue.startsWith('N') ? 'nips 2026' : 'iclr 2027',
      x.track,
      text(x.track),
      x.status,
      status(x),
      x.title,
      x.pt,
      ...x.by,
      ...(x.namecheck || []),
      ...x.pa,
      ...x.keywords,
      m.eng[x.topic],
      m.topics[x.topic],
      table[x.topic],
      x.focus,
      prefs.lex[x.focus],
      x.scope,
      prefs.lex[x.scope],
      x.agent ? 'agent 智能体' : '',
      x.multi ? 'multimodal 多模态' : '',
      x.area,
      ...(x.inst || []),
      x.abstract,
    ];
    const full = norm(parts.filter(Boolean).join(' '));
    return {
      full,
      compact: full.replaceAll(' ', ''),
      title: norm(x.title).replaceAll(' ', ''),
      code: norm([x.id, x.preprint, x.code, Number(code)].join(' ')),
    };
  }
  const fast = rows.map(fields);
  const selectors = ['scope', 'track', 'status', 'access'];
  const buttons = all('[data-quick]'),
    categories = all('[data-topic]'),
    venues = all('[data-venue]');
  const q = el('q'),
    per = 18;
  let state,
    filtered = [],
    lastHash = '',
    timer = 0;
  const blank = () => ({
    q: '',
    v: '',
    topic: '',
    saved: false,
    page: 1,
    sort: '',
    focus: '',
    ...Object.fromEntries(selectors.map((k) => [k, ''])),
  });
  const valid = (selector, value) => Array.from(el(selector).options).some((o) => o.value === value);
  function restore() {
    const p = new URLSearchParams(location.hash.slice(1));
    state = blank();
    state.q = (p.get('q') || '').slice(0, 300);
    if (['N', 'I'].includes(p.get('v'))) state.v = p.get('v');
    if (Object.hasOwn(topics, p.get('topic'))) state.topic = p.get('topic');
    state.saved = p.get('saved') === '1';
    for (const key of [...selectors, 'sort']) if (valid(key, p.get(key))) state[key] = p.get(key);
    state.page = Math.max(1, Math.min(Math.ceil(rows.length / per), parseInt(p.get('p'), 10) || 1));
    if (buttons.some((b) => b.dataset.quick === p.get('focus'))) state.focus = p.get('focus');
    const open = selectors.some((k) => state[k]);
    el('extra').hidden = !open;
    el('filterToggle').setAttribute('aria-expanded', String(open));
    q.value = state.q;
    if (location.hash === '#main' || location.hash === '#list') return;
  }
  function remember(push) {
    const params = new URLSearchParams();
    if (state.q.trim()) params.set('q', state.q.trim());
    for (const k of ['v', 'topic', ...selectors, 'sort']) if (state[k]) params.set(k, state[k]);
    if (state.focus) params.set('focus', state.focus);
    if (state.saved) params.set('saved', '1');
    if (state.page > 1) params.set('p', state.page);
    const hash = params.size ? '#' + params.toString() : '';
    if (el('switchLanguage')) el('switchLanguage').hash = hash;
    if (hash === location.hash || (!push && ['#main', '#list'].includes(location.hash) && !hash)) return;
    try {
      history[push ? 'pushState' : 'replaceState'](null, '', location.href.split('#')[0] + hash);
    } catch {
      lastHash = hash;
      location.hash = hash;
    }
  }
  function common(x) {
    if (state.saved && !saved.has(x.code)) return false;
    if (state.scope && x.scope !== state.scope) return false;
    if (state.focus && x.focus !== state.focus) return false;
    if (state.track && x.track !== state.track) return false;
    if (
      state.status === 'final'
        ? x.status === 'Conditional Accept'
        : state.status && state.status !== x.status
    )
      return false;
    if (
      (state.access === 'html' && !x.html) ||
      (state.access === 'ax' && !x.prepo) ||
      (state.access === 'file' && !x.local) ||
      (state.access === 'gap' && x.local)
    )
      return false;
    return true;
  }
  function matchScore(query, doc, x) {
    if (!query.length) return 0;
    let score = 0;
    for (const raw of query) {
      const term = raw.replaceAll(' ', '');
      if (!term) continue;
      const exact = doc.code.split(' ').includes(raw);
      if (!exact && !doc.full.includes(raw) && !doc.compact.includes(term)) return -1;
      score += exact ? 30 : doc.title.includes(term) ? 10 : 1;
      if (x.code.toLowerCase() === raw || x.id.toLowerCase() === raw || x.preprint === raw) score += 50;
    }
    return score;
  }
  function identifier(s) {
    const key = s.trim();
    const doi = key.match(/^(?:https?:\/\/)?(?:dx\.)?doi\.org\/(10\.[0-9]{4,9}\/.+)$/i);
    if (doi) return doi[1];
    const pre = key.match(
      /^(?:(?:https?:\/\/)?(?:www\.)?arxiv\.org\/(?:abs|pdf|html)\/|(?:https?:\/\/)?(?:dx\.)?doi\.org\/10\.48550\/arxiv\.|10\.48550\/arxiv\.|arxiv\s*:\s*)?(\d{4}\.\d{4,5})(?:v\d+)?(?:\.pdf)?(?:[?#].*)?$/i,
    );
    if (pre) return pre[1];
    if (/^https?:\/\/(?:www\.)?openreview\.net\/(?:forum|pdf)\?/i.test(key)) {
      try {
        return new URL(key).searchParams.get('id') || key;
      } catch {
        return key;
      }
    }
    const rec = key.match(/(?:^|\/)([nidp]\d{5,6})\.html(?:[?#].*)?$/i);
    return rec ? rec[1] : key;
  }
  function filter() {
    const query = (
      identifier(state.q)
        .toLowerCase()
        .match(/"[^"]+"|\S+/gu) || []
    )
      .map(norm)
      .filter(Boolean);
    const vcounts = { '': 0, N: 0, I: 0 };
    const topicsct = Object.fromEntries(['', ...Object.keys(topics)].map((key) => [key, 0]));
    let results = [];
    rows.forEach((x, k) => {
      if (!common(x)) return;
      const score = matchScore(query, fast[k], x);
      if (score < 0) return;
      const pk = !state.topic || state.topic === x.topic;
      const ok = !state.v || state.v === x.venue[0];
      if (ok) {
        topicsct['']++;
        topicsct[x.topic]++;
      }
      if (pk) {
        vcounts['']++;
        vcounts[x.venue[0]]++;
      }
      if (!ok || !pk) return;
      results.push({ x, score, k });
    });
    results.sort((a, b) => {
      if (state.sort === 'title') return a.x.title.localeCompare(b.x.title, 'en') || a.k - b.k;
      if (state.sort === 'code') return a.x.code.localeCompare(b.x.code);
      if (state.sort === 'venue') return b.x.venue.localeCompare(a.x.venue) || a.k - b.k;
      if (state.sort === 'html')
        return Number(!!b.x.html) - Number(!!a.x.html) || b.score - a.score || a.k - b.k;
      return b.score - a.score || a.k - b.k;
    });
    filtered = results.map((v) => v.x);
    state.page = Math.min(state.page, Math.max(1, Math.ceil(filtered.length / per)));
    for (const c of categories) {
      const k = c.dataset.topic;
      c.querySelector('span').textContent = fmt(topicsct[k]);
      c.setAttribute('aria-pressed', String(k === state.topic));
    }
    for (const b of venues) {
      const k = b.dataset.venue;
      b.querySelector('span').textContent = fmt(vcounts[k]);
      b.setAttribute('aria-pressed', String(k === state.v));
    }
  }
  function makePaper(x) {
    const names = authors(x);
    const long = names.length > 6;
    const who =
      names.slice(0, 6).map(h).join(', ') +
      (long ? t(' 等 ' + names.length + ' 人', ' + ' + (names.length - 6)) : '');
    const src = x.by.length ? '' : '<span class="source">' + h(source(x)) + '</span>';
    const by = '<p class="byline">' + src + who + '</p>';
    const meta =
      '<div class="rowmeta"><span class="venue">' +
      x.venue +
      '</span><span class="' +
      (x.status === 'Conditional Accept' ? 'hold' : '') +
      '">' +
      h(status(x)) +
      '</span><span>' +
      h(topics[x.topic]) +
      '</span>' +
      (x.scope === '相邻研究' ? '<span>' + text(x.scope) + '</span>' : '') +
      '</div>';
    const detail = prefs.home + 'papers/' + x.code.toLowerCase() + '.html';
    const title = off
      ? '<button type="button" data-toggle="' +
        x.code +
        '" aria-controls="extra-' +
        x.code +
        '" aria-expanded="false">' +
        h(x.title) +
        '</button>'
      : '<a href="' + detail + '">' + h(x.title) + '</a>';
    let links = '';
    if (off) links += out(x.localhtml, '本地阅读', 'mainlink', false);
    const htmlVersion = x.html.match(/v\d+$/)?.[0] || '';
    const olderHtml = htmlVersion && x.axversion && htmlVersion !== x.axversion;
    links += out(
      x.html,
      t('HTML 全文', 'HTML') + (olderHtml ? ' ' + htmlVersion : ''),
      off ? '' : 'mainlink',
    );
    if (off && x.local) links += out(x.local, 'PDF', '', false);
    else links += out(x.paper, 'PDF');
    links += out(x.record, x.venue.startsWith('N') ? t('会议页', 'Venue') : 'OpenReview');
    const details = t(off ? '摘要与题录' : '更多信息', 'Details');
    links +=
      '<button type="button" data-toggle="' +
      x.code +
      '" aria-expanded="false" aria-controls="extra-' +
      x.code +
      '"><span>' +
      details +
      '</span>' +
      sym('down') +
      '</button>';
    const keywords = x.keywords.length
      ? '<div class="keywords">' + x.keywords.map((u) => '<span>' + h(u) + '</span>').join('') + '</div>'
      : '';
    const quiet = '<span>' + h(text(x.focus)) + '</span>';
    let extra = long ? '<p>' + h(source(x)) + ' · ' + h(names.join(', ')) + '</p>' : '';
    extra += keywords;
    if (x.abstract) extra += '<p lang="en" class="abstract">' + h(x.abstract) + '</p>';
    const rest = [x.code, x.id, text(x.track), text(x.scope)];
    extra += '<p class="byline">' + h(rest.join(' · ')) + '</p>';
    if (x.doi)
      extra +=
        '<p class="byline">' +
        t('预印本 DOI', 'Preprint DOI') +
        ' · ' +
        out('https://doi.org/' + x.doi, x.doi) +
        ' · ' +
        h(x.prepo) +
        (x.axversion ? ' · ' + h(x.axversion) : '') +
        ' · ' +
        h(x.axlast || x.axdate) +
        '</p>';
    if (olderHtml)
      extra +=
        '<p class="byline">' +
        h(
          t(
            '网页版为 ' + htmlVersion + '，预印本记录已更新至 ' + x.axversion + '。',
            'HTML opens ' + htmlVersion + '. The preprint record lists ' + x.axversion + '.',
          ),
        ) +
        '</p>';
    if (x.subjects?.length)
      extra +=
        '<p class="byline">' +
        t('arXiv 学科', 'arXiv subjects') +
        ' · ' +
        h(x.subjects.join(' · ')) +
        '</p>';
    if (off && x.suppurl) extra += '<p class="byline">' + out(x.suppurl, x.suppkind) + '</p>';
    if (x.pt) extra += '<p class="byline">' + t('预印本题名为 ', 'Preprint title is ') + h(x.pt) + '</p>';
    if (x.pa.length && x.pa.join('|') !== names.join('|'))
      extra +=
        '<p class="byline">' + t('预印本署名为 ', 'Preprint authors are ') + h(x.pa.join(', ')) + '</p>';
    if (off) {
      if (x.version) extra += '<p class="byline">' + h(x.version) + ' · ' + x.pages + ' 页</p>';
      if (x.pdfname) extra += '<p class="byline">本地稿题名为 ' + h(x.pdfname) + '</p>';
      if (x.inst.length)
        extra += '<p class="byline">机构信息来自会议资料 · ' + h(x.inst.join(' / ')) + '</p>';
      if (!x.local) extra += '<p class="tip">本地 PDF 暂缺，可用原站链接核对。</p>';
    }
    extra +=
      '<div class="links">' +
      (x.preprint
        ? out('https://arxiv.org/abs/' + x.preprint, 'arXiv ' + x.preprint) +
          out('https://arxiv.org/pdf/' + x.preprint, t('预印本 PDF', 'Preprint PDF'))
        : '') +
      (x.record !== x.forum ? out(x.forum, 'OpenReview') : '') +
      (off && x.local ? out(x.paper, '原站 PDF') : '') +
      (!off
        ? '<a href="' +
          detail +
          '">' +
          t('独立页面与引用', 'Citation & full record') +
          sym('arrow') +
          '</a>'
        : '') +
      '</div>';
    return (
      '<article class="paper" id="r-' +
      x.code +
      '">' +
      meta +
      '<button class="icon save" data-code="' +
      x.code +
      '" aria-pressed="false">' +
      sym('save') +
      '</button><h3 lang="en">' +
      title +
      '</h3>' +
      by +
      '<div class="paperfloor"><div class="links">' +
      links +
      '</div><div class="quiet">' +
      quiet +
      '</div></div><div class="more" id="extra-' +
      x.code +
      '" hidden>' +
      extra +
      '</div></article>'
    );
  }
  function pages() {
    const n = Math.ceil(filtered.length / per),
      cur = state.page;
    if (n <= 1) return '';
    const item = (j, label, aria) =>
      '<button type="button" data-page="' +
      j +
      '" aria-label="' +
      aria +
      '" ' +
      (label !== String(j) ? '' : j === cur ? 'aria-current="page"' : '') +
      (j < 1 || j > n ? ' disabled' : '') +
      '>' +
      label +
      '</button>';
    const nums = Array.from({ length: n }, (_, k) => k + 1).filter(
      (j) =>
        j === 1 ||
        j === n ||
        Math.abs(j - cur) <= 1 ||
        (cur <= 3 && j <= 4) ||
        (cur >= n - 2 && j >= n - 3),
    );
    return (
      item(cur - 1, sym('prev'), t('上一页', 'Previous page')) +
      nums
        .map(
          (j, k) =>
            (k && j - nums[k - 1] > 1 ? '<span>…</span>' : '') +
            item(j, String(j), t('第 ' + j + ' 页', 'Page ' + j)),
        )
        .join('') +
      item(cur + 1, sym('next'), t('下一页', 'Next page'))
    );
  }
  function paint({ push = false, scroll = false } = {}) {
    filter();
    remember(push);
    el('openSaved').setAttribute('aria-pressed', String(state.saved));
    for (const b of buttons) b.setAttribute('aria-pressed', String(state.focus === b.dataset.quick));
    el('topicLabel').textContent = topics[state.topic] || t('全部主题', 'All topics');
    for (const key of [...selectors, 'sort']) el(key).value = state[key];
    el('hot').hidden = !!state.q;
    el('clearSearch').hidden = !state.q;
    const active = selectors.filter((k) => state[k]);
    const condition =
      active.length || state.v || state.focus || state.q || state.topic || state.sort || state.saved;
    el('reset').hidden = !condition;
    el('filterText').textContent = t('更多', 'More') + (active.length ? ' (' + active.length + ')' : '');
    const prompts = [];
    if (state.saved)
      prompts.push(
        t('正在查看阅读清单。收藏保存在当前浏览器。', 'Showing your reading list, saved in this browser.'),
      );
    if (active.length && el('extra').hidden)
      prompts.push(active.map((k) => el(k).selectedOptions[0].textContent).join(' · '));
    el('context').textContent = prompts.join(' ');
    el('context').hidden = !prompts.length;
    el('download').disabled = !filtered.length;
    el('countText').innerHTML =
      '<strong>' +
      fmt(filtered.length) +
      '</strong> ' +
      t('篇论文', filtered.length === 1 ? 'paper' : 'papers');
    if (filtered.length) {
      const start = (state.page - 1) * per;
      el('papers').innerHTML = filtered
        .slice(start, start + per)
        .map(makePaper)
        .join('');
    } else {
      const empty = state.saved && !saved.size;
      el('papers').innerHTML =
        '<div class="empty"><h2>' +
        (empty ? t('阅读清单还是空的', 'No saved papers yet') : t('没有匹配的论文', 'No matching papers')) +
        '</h2><p>' +
        (empty
          ? t('点击论文右上角的书签，就能把它放进清单。', 'Use the bookmark next to any title to save it.')
          : t(
              '试着减少一个筛选条件，或改用英文关键词。',
              'Remove a filter or try a shorter search term.',
            )) +
        '</p><button class="btn" id="emptyReset">' +
        t('查看全部论文', 'Show all papers') +
        '</button></div>';
    }
    el('pager').innerHTML = pages();
    showSaved();
    if (scroll) {
      el('results').focus({ preventScroll: true });
      el('results').scrollIntoView({ block: 'start' });
    }
  }
  function apply(scroll = false) {
    clearTimeout(timer);
    state.page = 1;
    paint({ push: true, scroll });
  }
  function reset() {
    q.value = '';
    state = blank();
    el('extra').hidden = true;
    el('filterToggle').setAttribute('aria-expanded', 'false');
    el('facets').hidden = true;
    el('topicToggle').setAttribute('aria-expanded', 'false');
    apply();
    if (el('q').getBoundingClientRect().top < 0) el('list').scrollIntoView({ block: 'start' });
  }
  el('brand').addEventListener('click', (event) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    reset();
    window.scrollTo({ top: 0 });
  });
  el('clearSearch').onclick = () => {
    state.q = '';
    q.value = '';
    apply();
    q.focus();
  };
  document.addEventListener('keydown', (ev) => {
    if (
      ev.key === '/' &&
      !ev.ctrlKey &&
      !ev.metaKey &&
      !ev.altKey &&
      !ev.target.closest('input,textarea,select,[contenteditable]')
    ) {
      ev.preventDefault();
      q.focus();
      q.select();
    }
    if (ev.key === 'Escape' && document.activeElement === q) {
      ev.preventDefault();
      if (q.value) el('clearSearch').click();
      else q.blur();
    }
  });
  el('searchForm').onsubmit = (ev) => {
    ev.preventDefault();
    state.q = q.value;
    apply(false);
  };
  q.addEventListener('input', (ev) => {
    if (ev.isComposing) return;
    clearTimeout(timer);
    state.q = q.value;
    state.page = 1;
    timer = setTimeout(() => paint(), 100);
  });
  el('openSaved').onclick = () => {
    if (state.saved) state.saved = false;
    else {
      state = blank();
      state.saved = true;
      q.value = '';
    }
    apply();
  };
  el('reset').onclick = reset;
  for (const b of venues)
    b.onclick = () => {
      state.v = b.dataset.venue;
      apply();
    };
  for (const btn of categories)
    btn.onclick = () => {
      state.topic = btn.dataset.topic;
      el('facets').hidden = true;
      el('topicToggle').setAttribute('aria-expanded', 'false');
      apply(window.scrollY > el('list').offsetTop + 30);
    };
  for (const b of buttons)
    b.onclick = () => {
      state.focus = state.focus === b.dataset.quick ? '' : b.dataset.quick;
      apply();
    };
  for (const key of [...selectors, 'sort'])
    el(key).onchange = () => {
      state[key] = el(key).value;
      apply();
    };
  for (const [button, area] of [
    ['filterToggle', 'extra'],
    ['topicToggle', 'facets'],
  ]) {
    el(button).onclick = () => {
      const content = el(area);
      content.hidden = !content.hidden;
      el(button).setAttribute('aria-expanded', String(!content.hidden));
      if (area === 'extra') paint();
    };
  }
  el('papers').addEventListener('click', (ev) => {
    if (ev.target.closest('#emptyReset')) reset();
    const b = ev.target.closest('[data-toggle]');
    if (!b) return;
    const code = b.dataset.toggle,
      panel = el('extra-' + code);
    panel.hidden = !panel.hidden;
    for (const other of all('[data-toggle="' + code + '"]')) {
      other.setAttribute('aria-expanded', String(!panel.hidden));
      const caption = other.querySelector('span');
      if (caption)
        caption.textContent = panel.hidden
          ? t(off ? '摘要与题录' : '更多信息', 'Details')
          : t('收起', 'Less');
    }
  });
  el('pager').addEventListener('click', (ev) => {
    const b = ev.target.closest('[data-page]');
    if (!b || b.disabled) return;
    state.page = Number(b.dataset.page);
    paint({ push: true, scroll: true });
  });
  window.addEventListener('hashchange', () => {
    if (location.hash === lastHash && lastHash) {
      lastHash = '';
      return;
    }
    if (location.hash === '#main' || location.hash === '#list') return;
    restore();
    paint();
  });
  window.addEventListener('lsp:change', () => {
    if (state.saved) paint();
  });
  function csvValue(value) {
    const v = String(value ?? '').replaceAll(/\r?\n/g, ' ');
    return '"' + (/^\s*[=+\-@\t\r]/.test(v) ? "'" : '') + v.replaceAll('"', '""') + '"';
  }
  el('download').onclick = () => {
    if (!filtered.length) return;
    const header = en
      ? [
          'Index ID',
          'Venue',
          'Track',
          'Status',
          'Title',
          'Authors',
          'Attribution',
          'Keywords',
          'Topic',
          'Scope',
          'Model',
          'OpenReview ID',
          'Record',
          'OpenReview',
          'Full text HTML',
          'PDF',
          'arXiv',
          'Preprint title',
          'Preprint authors',
          'Permanent record',
        ]
      : [
          '馆藏号',
          '会议',
          '会议分轨',
          '录用与展示',
          '题名',
          '作者',
          '署名来源',
          '原始关键词',
          '主题',
          '范围',
          '模型与场景',
          'OpenReview ID',
          '论文页',
          'OpenReview',
          '在线 HTML',
          'PDF',
          'arXiv',
          '预印本题名',
          '预印本作者',
          '题录固定链接',
        ];
    header.push(
      ...(en
        ? [
            'Preprint DOI',
            'arXiv subjects',
            'First submitted',
            'Version',
            'Version submitted',
            'Preprint host',
          ]
        : ['预印本 DOI', 'arXiv 学科', '首次提交', '预印本版本', '该版本提交日期', '预印本平台']),
    );
    if (off) header.push('原文摘要', '本地 HTML', '本地 PDF', '文件版本');
    const table = [
      header,
      ...filtered.map((x) => {
        const v = [
          x.code,
          x.venue,
          text(x.track),
          status(x),
          x.title,
          authors(x).join('; '),
          source(x),
          x.keywords.join('; '),
          topics[x.topic],
          text(x.scope),
          text(x.focus),
          x.id,
          x.record,
          x.forum,
          x.html,
          x.paper,
          x.preprint ? 'https://arxiv.org/abs/' + x.preprint : '',
          x.pt,
          x.pa.join('; '),
          m.root + (en ? 'en/' : '') + 'papers/' + x.code.toLowerCase() + '.html',
        ];
        v.push(x.doi, (x.subjects || []).join('; '), x.axdate, x.axversion, x.axlast, x.prepo);
        if (off) v.push(x.abstract, x.localhtml, x.local, x.version);
        return v;
      }),
    ];
    const data = '\ufeff' + table.map((row) => row.map(csvValue).join(',')).join('\r\n');
    const u = URL.createObjectURL(new Blob([data], { type: 'text/csv;charset=utf-8' }));
    const a = document.createElement('a');
    a.href = u;
    a.download =
      'LLM-Safety-' + (state.saved ? 'Reading-List-' : '') + filtered.length + '-' + m.stamp + '.csv';
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(u), 8000);
  };
  restore();
  paint();
})();
