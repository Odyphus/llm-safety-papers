'use strict';
const prefs = JSON.parse(document.getElementById('settings').textContent);
const el = (id) => document.getElementById(id);
const t = (cn, en) => (prefs.en ? en : cn);
const wallet = 'lsp.reading.v1';
let saved = new Set();
let toastTimer = 0;
function notify(text) {
  const msg = el('toast');
  msg.textContent = text;
  msg.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    msg.hidden = true;
  }, 3200);
}
function readLocal() {
  try {
    const data = JSON.parse(localStorage.getItem(wallet) || '[]');
    if (Array.isArray(data))
      saved = new Set(data.filter((id) => typeof id === 'string' && /^[INDP][0-9]{5,6}$/.test(id)));
  } catch {
    /* A private session can still keep a list in memory. */
  }
}
function showSaved() {
  if (el('savedN')) el('savedN').textContent = String(saved.size);
  for (const button of document.querySelectorAll('.save[data-code]')) {
    const yes = saved.has(button.dataset.code);
    const label = yes ? t('移出清单', 'Remove from list') : t('加入清单', 'Save');
    button.setAttribute('aria-pressed', String(yes));
    button.setAttribute('aria-label', label + ' ' + button.dataset.code);
    button.title = label;
    const caption = button.querySelector('span');
    if (caption) caption.textContent = label;
  }
}
function saveOne(code) {
  const had = saved.has(code);
  if (had) saved.delete(code);
  else saved.add(code);
  let msg = had
    ? t('已从清单移除', 'Removed from list')
    : t('已加入阅读清单', 'Saved to your reading list');
  try {
    localStorage.setItem(wallet, JSON.stringify(Array.from(saved)));
  } catch {
    msg = t(
      '浏览器限制了保存，清单只在本页有效。',
      'Storage is unavailable. This list lasts until you leave the page.',
    );
  }
  showSaved();
  notify(msg);
  window.dispatchEvent(new Event('lsp:change'));
}
readLocal();
showSaved();
window.addEventListener('storage', (e) => {
  if (e.key === wallet) {
    readLocal();
    showSaved();
    window.dispatchEvent(new Event('lsp:change'));
  }
});
window.addEventListener('pageshow', (e) => {
  if (e.persisted) {
    readLocal();
    showSaved();
    window.dispatchEvent(new Event('lsp:change'));
  }
});
document.addEventListener('click', (e) => {
  const btn = e.target.closest('button.save');
  if (btn) saveOne(btn.dataset.code);
});
el('theme').addEventListener('click', () => {
  const r = document.documentElement;
  const mode = r.dataset.theme === 'dark' ? 'light' : 'dark';
  r.dataset.theme = mode;
  try {
    localStorage.setItem('lsp-theme', mode);
  } catch {}
});
el('copyBib')?.addEventListener('click', async () => {
  const node = el('citation');
  try {
    await navigator.clipboard.writeText(node.textContent);
    notify(t('已复制引用模板', 'Citation copied'));
  } catch {
    const rg = document.createRange();
    rg.selectNodeContents(node);
    const s = window.getSelection();
    s.removeAllRanges();
    s.addRange(rg);
    notify(t('已选中引用模板，请按 Ctrl+C 或 ⌘C 复制。', 'Selected. Press Ctrl+C or ⌘C to copy.'));
  }
});
