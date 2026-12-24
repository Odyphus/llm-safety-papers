(function () {
  'use strict';
  let t = '';
  try {
    t = localStorage.getItem('lsp-theme');
  } catch {}
  document.documentElement.dataset.theme =
    t === 'dark' || t === 'light'
      ? t
      : window.matchMedia('(prefers-color-scheme: dark)').matches
        ? 'dark'
        : 'light';
})();
