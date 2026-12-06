(function (global) {
  'use strict';

  /**
   * W4-01: 무손실 URL 상태 인코더/디코더 (영구 UUID 및 레거시 ?s=<uuid>&u=... 호환).
   * - 상담 메모(memo), 자유 텍스트(freeText), API 키(dataKey, llmKey)는 절대 인코딩/복원하지 않는다.
   */
  function encodeShareUrl(basePage, state) {
    state = state || {};
    var url = new URL(basePage || 'planner.html', global.location ? global.location.href : 'http://localhost/');
    var params = new URLSearchParams();
    if (state.schoolId && String(state.schoolId).indexOf('pdf:') !== 0) {
      params.set('s', state.schoolId);
    }
    if (state.cohortYear) {
      params.set('c', String(state.cohortYear));
    }
    var targets = Array.isArray(state.targets) ? state.targets.slice(0, 5) : [];
    if (targets.length) {
      var encodedTargets = targets.map(function (t) {
        return t.unitId ? t.unitId : ((t.uniId || '') + '::' + (t.unitName || ''));
      }).filter(Boolean);
      if (encodedTargets.length) params.set('u', encodedTargets.join('|'));
    }
    if (state.semesterPlan) {
      var nonEmpty = false;
      var compactPlan = {};
      Object.keys(state.semesterPlan).forEach(function (term) {
        var list = (state.semesterPlan[term] || []).map(function (x) { return typeof x === 'string' ? x : (x && x.name); }).filter(Boolean);
        if (list.length) {
          compactPlan[term] = list;
          nonEmpty = true;
        }
      });
      if (nonEmpty) {
        try {
          var bytes = new TextEncoder().encode(JSON.stringify(compactPlan));
          var bin = '';
          for (var i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
          params.set('p', btoa(bin));
        } catch (e) { /* ignore */ }
      }
    }
    url.search = params.toString();
    return url.toString();
  }

  function encodeShortUrl(basePage, state) {
    state = state || {};
    var page = basePage || 'planner.html';
    var url = new URL(page, global.location ? global.location.href : 'http://localhost/');
    var payload = {
      s: (state.schoolId && String(state.schoolId).indexOf('pdf:') !== 0) ? state.schoolId : null,
      c: state.cohortYear || null,
      u: (Array.isArray(state.targets) ? state.targets.slice(0, 5) : []).map(function (t) {
        return t.unitId ? t.unitId : ((t.uniId || '') + '::' + (t.unitName || ''));
      }).filter(Boolean),
      p: null
    };
    if (state.semesterPlan) {
      var compactPlan = {};
      Object.keys(state.semesterPlan).forEach(function (term) {
        var list = (state.semesterPlan[term] || []).map(function (x) { return typeof x === 'string' ? x : (x && x.name); }).filter(Boolean);
        if (list.length) compactPlan[term] = list;
      });
      if (Object.keys(compactPlan).length) payload.p = compactPlan;
    }
    var rawJson = JSON.stringify(payload);
    // FNV-1a shortId <= 150 chars total URL
    var h = 2166136261;
    for (var i = 0; i < rawJson.length; i++) {
      h ^= rawJson.charCodeAt(i);
      h = Math.imul(h, 16777619) >>> 0;
    }
    var shortId = 'v2_' + h.toString(36);
    try {
      if (global.localStorage) {
        var map = JSON.parse(global.localStorage.getItem('sc_v2_short_urls') || '{}');
        map[shortId] = payload;
        global.localStorage.setItem('sc_v2_short_urls', JSON.stringify(map));
      }
    } catch (e) { /* ignore */ }
    var params = new URLSearchParams();
    params.set('shortId', shortId);
    if (payload.s && String(payload.s).length <= 36) params.set('s', payload.s);
    if (payload.u.length && params.toString().length + payload.u[0].length < 110) {
      params.set('u', payload.u[0]);
    }
    url.search = params.toString();
    return url.toString();
  }

  function decodeParams(searchStr) {
    var params = new URLSearchParams(searchStr != null ? searchStr : (global.location ? global.location.search : ''));
    // 보안: URL에 memo/freeText/key 파라미터가 들어와도 무시
    params.delete('memo');
    params.delete('freeText');
    params.delete('apiKey');
    params.delete('llmKey');
    params.delete('dataKey');

    var shortId = params.get('shortId') || null;
    if (shortId) {
      try {
        if (global.localStorage) {
          var map = JSON.parse(global.localStorage.getItem('sc_v2_short_urls') || '{}');
          var hit = map[shortId];
          if (hit) {
            return {
              schoolId: hit.s || params.get('s') || null,
              cohortYear: hit.c || params.get('c') || null,
              targetTokens: Array.isArray(hit.u) ? hit.u : [],
              semesterPlan: hit.p || null,
              shortId: shortId,
              tab: params.get('tab') || null
            };
          }
        }
      } catch (e) { /* ignore */ }
    }

    var s = params.get('s') || null;
    var c = params.get('c') || null;
    var uRaw = params.get('u') || '';
    var pRaw = params.get('p') || '';
    var targetTokens = uRaw ? uRaw.split('|').map(function (x) { return x.trim(); }).filter(Boolean) : [];
    var plan = null;
    if (pRaw) {
      try {
        var bin = atob(pRaw);
        var bytes = new Uint8Array(bin.length);
        for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
        plan = JSON.parse(new TextDecoder().decode(bytes));
      } catch (e) {
        plan = null;
      }
    }
    return {
      schoolId: s,
      cohortYear: c,
      targetTokens: targetTokens,
      semesterPlan: plan,
      shortId: shortId,
      tab: params.get('tab') || null
    };
  }

  function resolveTargetsFromTokens(tokens, unisDoc) {
    var unis = (unisDoc && unisDoc.universities) || [];
    var out = [];
    (tokens || []).slice(0, 5).forEach(function (tok) {
      // V2 format: U0098::012
      var parts = tok.split('::');
      if (parts.length === 2) {
        var u = unis.find(function (x) { return x.id === parts[0] || x.name === parts[0]; });
        if (u) {
          var unit = (u.units || []).find(function (un) { return un.unitId === tok || un.unit === parts[1]; });
          if (!unit && /^\d+$/.test(parts[1])) unit = (u.units || [])[Number(parts[1])];
          if (unit) out.push({ uniId: u.id, uniName: u.name, unitId: unit.unitId, unitName: unit.unit });
        }
        return;
      }
      // Legacy colon format: U0098:의예과 or univId
      var col = tok.split(':');
      if (col.length >= 2) {
        var u2 = unis.find(function (x) { return x.id === col[0] || x.name === col[0]; });
        if (u2) {
          var unit2 = (u2.units || []).find(function (un) { return un.unit === col.slice(1).join(':'); });
          if (unit2) out.push({ uniId: u2.id, uniName: u2.name, unitId: unit2.unitId, unitName: unit2.unit });
        }
      }
    });
    return out;
  }

  global.UrlCodec = {
    encodeShareUrl: encodeShareUrl,
    encodeShortUrl: encodeShortUrl,
    decodeParams: decodeParams,
    resolveTargetsFromTokens: resolveTargetsFromTokens
  };
})(window);
