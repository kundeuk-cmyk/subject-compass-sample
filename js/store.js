/* 과목나침반 — 로컬 저장소(localStorage) 유틸
 * 모든 설정과 마지막 선택은 이 브라우저에만 저장됩니다. 서버 전송 없음. */
(function (global) {
  'use strict';

  var PREFIX = 'subjectCompass.v1.';
  var KEYS = {
    settings: PREFIX + 'settings',
    selection: PREFIX + 'selection'
  };

  var DEFAULT_SETTINGS = {
    dataKey: '',
    llmProvider: 'none',
    llmKey: '',
    llmModel: ''
  };

  function safeParse(raw, fallback) {
    if (!raw) return fallback;
    try {
      var v = JSON.parse(raw);
      return (v && typeof v === 'object') ? v : fallback;
    } catch (e) {
      return fallback;
    }
  }

  var Store = {
    KEYS: KEYS,

    getSettings: function () {
      var s = safeParse(localStorage.getItem(KEYS.settings), {});
      return Object.assign({}, DEFAULT_SETTINGS, s);
    },

    saveSettings: function (patch) {
      var next = Object.assign({}, Store.getSettings(), patch || {});
      localStorage.setItem(KEYS.settings, JSON.stringify(next));
      return next;
    },

    clearSettings: function () {
      localStorage.removeItem(KEYS.settings);
      return Object.assign({}, DEFAULT_SETTINGS);
    },

    getSelection: function () {
      return safeParse(localStorage.getItem(KEYS.selection), {});
    },

    saveSelection: function (patch) {
      var next = Object.assign({}, Store.getSelection(), patch || {});
      localStorage.setItem(KEYS.selection, JSON.stringify(next));
      return next;
    },

    clearAll: function () {
      Object.keys(KEYS).forEach(function (k) { localStorage.removeItem(KEYS[k]); });
    },

    available: (function () {
      try {
        var t = PREFIX + 'test';
        localStorage.setItem(t, '1');
        localStorage.removeItem(t);
        return true;
      } catch (e) {
        return false;
      }
    })()
  };

  /* ---------- 공통 헬퍼 ---------- */
  var Util = {
    esc: function (s) {
      return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
        return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c];
      });
    },
    num: function (n) {
      if (n == null || isNaN(n)) return '–';
      return Number(n).toLocaleString('ko-KR');
    },
    toast: function (msg, ms) {
      var el = document.getElementById('toast');
      if (!el) return;
      el.textContent = msg;
      el.classList.add('is-on');
      clearTimeout(el._t);
      el._t = setTimeout(function () { el.classList.remove('is-on'); }, ms || 2200);
    },
    debounce: function (fn, wait) {
      var t;
      return function () {
        var args = arguments, self = this;
        clearTimeout(t);
        t = setTimeout(function () { fn.apply(self, args); }, wait || 160);
      };
    },
    copy: function (text, okMsg) {
      if (!text) return;
      var done = function () { Util.toast(okMsg || '복사했습니다'); };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, function () { Util.legacyCopy(text, done); });
      } else {
        Util.legacyCopy(text, done);
      }
    },
    legacyCopy: function (text, done) {
      try {
        var ta = document.createElement('textarea');
        ta.value = text;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed';
        ta.style.top = '-1000px';
        document.body.appendChild(ta);
        ta.select();
        var ok = document.execCommand('copy');
        document.body.removeChild(ta);
        if (ok) done();
        else Util.toast('복사에 실패했습니다 — 주소창의 링크를 직접 복사해 주세요');
      } catch (e) {
        Util.toast('복사에 실패했습니다 — 주소창의 링크를 직접 복사해 주세요');
      }
    }
  };

  global.Store = Store;
  global.Util = Util;
})(window);
