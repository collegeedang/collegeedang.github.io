/* ==========================================================================
   데일리 툴 허브 · 공통 UI 스크립트 (테마 전환)
   ========================================================================== */
(function () {
  'use strict';

  var KEY = 'rh-theme';
  var root = document.documentElement;

  function storedTheme() {
    try {
      var v = localStorage.getItem(KEY);
      return v === 'light' || v === 'dark' ? v : null;
    } catch (e) {
      return null;
    }
  }

  function systemTheme() {
    return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches
      ? 'dark'
      : 'light';
  }

  function currentTheme() {
    return root.getAttribute('data-theme') || systemTheme();
  }

  var saved = storedTheme();
  if (saved) {
    root.setAttribute('data-theme', saved);
  }

  function updateButton(btn) {
    var mode = currentTheme();
    var goingTo = mode === 'dark' ? '라이트' : '다크';
    btn.textContent = mode === 'dark' ? '☀️' : '🌙';
    btn.setAttribute('aria-label', goingTo + ' 모드로 전환');
    btn.setAttribute('title', goingTo + ' 모드로 전환');
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) {
      meta.setAttribute('content', mode === 'dark' ? '#0d1014' : '#0f9d6b');
    }
  }

  function init() {
    var btn = document.querySelector('.theme-toggle');
    if (!btn) return;
    updateButton(btn);
    btn.addEventListener('click', function () {
      var next = currentTheme() === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      try {
        localStorage.setItem(KEY, next);
      } catch (e) { /* 저장 불가 시 현재 세션에만 적용 */ }
      updateButton(btn);
    });

    if (window.matchMedia) {
      var mq = window.matchMedia('(prefers-color-scheme: dark)');
      var onChange = function () {
        if (!storedTheme()) updateButton(btn);
      };
      if (mq.addEventListener) mq.addEventListener('change', onChange);
      else if (mq.addListener) mq.addListener(onChange);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
