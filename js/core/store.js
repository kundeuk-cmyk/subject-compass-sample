(function (global) {
  'use strict';

  /**
   * W4-01: 통합 상태·저장소 관리자.
   * - API 키(dataKey, llmKey) 및 로컬 PDF 업로드 결과(pdf:...)는 sessionStorage에 보관한다.
   * - 설정 내보내기(exportSettings)에서 API 키는 완전 제외한다.
   * - 상담 메모는 localStorage에만 분리 보관하며 공유 URL/외부 LLM 전송 대상에서 배제한다.
   */
  var KEYS = {
    CTX: 'sc_v2_context',
    SCENARIOS: 'sc_v2_scenarios',
    MEMOS: 'sc_v2_memos',
    SETTINGS_PREF: 'sc_v2_settings_pref',
    BOOKMARKS: 'sc_v2_bookmarks',
    RECENT: 'sc_v2_recent',
    SHORT_URLS: 'sc_v2_short_urls',
    SESSION_SECRETS: 'sc_v2_session_secrets',
    SESSION_PDF: 'sc_v2_session_pdf'
  };

  var SLUG = {
    '서울': 'seoul', '부산': 'busan', '대구': 'daegu', '인천': 'incheon',
    '전남광주': 'jeonnam-gwangju', '대전': 'daejeon', '울산': 'ulsan', '세종': 'sejong',
    '경기': 'gyeonggi', '강원': 'gangwon', '충북': 'chungbuk', '충남': 'chungnam',
    '전북': '전북', '전북_slug': 'jeonbuk'
  };
  SLUG['전북'] = 'jeonbuk';
  SLUG['경북'] = 'gyeongbuk';
  SLUG['경남'] = 'gyeongnam';
  SLUG['제주'] = 'jeju';

  var memFallback = { local: {}, session: {} };

  function readStorage(kind, key, fallback) {
    try {
      var st = kind === 'session' ? global.sessionStorage : global.localStorage;
      var raw = st ? st.getItem(key) : memFallback[kind][key];
      return raw ? JSON.parse(raw) : fallback;
    } catch (e) {
      var m = memFallback[kind][key];
      return m ? JSON.parse(m) : fallback;
    }
  }

  function writeStorage(kind, key, val) {
    var s = JSON.stringify(val);
    try {
      var st = kind === 'session' ? global.sessionStorage : global.localStorage;
      if (st) st.setItem(key, s);
      else memFallback[kind][key] = s;
    } catch (e) {
      memFallback[kind][key] = s;
    }
  }

  function removeStorage(kind, key) {
    try {
      var st = kind === 'session' ? global.sessionStorage : global.localStorage;
      if (st) st.removeItem(key);
    } catch (e) { /* ignore */ }
    delete memFallback[kind][key];
  }

  function defaultContext() {
    return {
      selectedSchoolId: null,
      selectedSchoolName: '',
      cohortYear: '2026',
      targets: [],           // [{ uniId, unitId, uniName, unitName }] max 5
      compareSchoolIds: [],  // max 3
      semesterPlan: { '1-1': [], '1-2': [], '2-1': [], '2-2': [], '3-1': [], '3-2': [] },
      activeScenarioId: null
    };
  }

  function getContext() {
    var ctx = readStorage('local', KEYS.CTX, null);
    return Object.assign(defaultContext(), ctx || {});
  }

  function updateContext(patch) {
    var cur = getContext();
    var next = Object.assign({}, cur, patch || {});
    if (Array.isArray(next.targets) && next.targets.length > 5) {
      next.targets = next.targets.slice(0, 5);
    }
    if (Array.isArray(next.compareSchoolIds) && next.compareSchoolIds.length > 3) {
      next.compareSchoolIds = next.compareSchoolIds.slice(0, 3);
    }
    writeStorage('local', KEYS.CTX, next);
    return next;
  }

  // ---- API 키 & 세션 설정 (sessionStorage 기본, 내보내기 제외) ----
  function getSecrets() {
    return readStorage('session', KEYS.SESSION_SECRETS, { dataKey: '', llmKey: '' });
  }

  function saveSecrets(patch) {
    var cur = getSecrets();
    var next = Object.assign({}, cur, patch || {});
    writeStorage('session', KEYS.SESSION_SECRETS, next);
    return next;
  }

  function clearSecrets() {
    removeStorage('session', KEYS.SESSION_SECRETS);
  }

  function getSettings() {
    var pref = readStorage('local', KEYS.SETTINGS_PREF, { llmProvider: 'none', llmModel: '' });
    var sec = getSecrets();
    return Object.assign({}, pref, {
      dataKey: sec.dataKey || '',
      llmKey: sec.llmKey || ''
    });
  }

  function saveSettings(patch) {
    patch = patch || {};
    var pref = readStorage('local', KEYS.SETTINGS_PREF, { llmProvider: 'none', llmModel: '' });
    if (patch.llmProvider !== undefined) pref.llmProvider = patch.llmProvider;
    if (patch.llmModel !== undefined) pref.llmModel = patch.llmModel;
    writeStorage('local', KEYS.SETTINGS_PREF, pref);
    var secPatch = {};
    if (patch.dataKey !== undefined) secPatch.dataKey = patch.dataKey;
    if (patch.llmKey !== undefined) secPatch.llmKey = patch.llmKey;
    if (Object.keys(secPatch).length) saveSecrets(secPatch);
    return getSettings();
  }

  function exportSettings() {
    var pref = readStorage('local', KEYS.SETTINGS_PREF, { llmProvider: 'none', llmModel: '' });
    // API 키(dataKey, llmKey) 및 상담 메모는 설정 내보내기에 절대 포함하지 않음
    return {
      schemaVersion: '2.0',
      exportedAt: new Date().toISOString(),
      preferences: {
        llmProvider: pref.llmProvider || 'none',
        llmModel: pref.llmModel || ''
      },
      context: getContext(),
      scenarios: getScenarios()
    };
  }

  function importSettings(data) {
    if (!data || typeof data !== 'object') throw new Error('올바른 설정 JSON이 아닙니다.');
    if (data.preferences) {
      saveSettings({
        llmProvider: data.preferences.llmProvider || 'none',
        llmModel: data.preferences.llmModel || ''
      });
    }
    if (data.context) updateContext(data.context);
    if (Array.isArray(data.scenarios)) {
      writeStorage('local', KEYS.SCENARIOS, data.scenarios.slice(0, 10));
    }
  }

  // ---- 로컬 PDF 업로드 결과 (sessionStorage — 7개 페이지 이동 간 유지) ----
  function getPdfSchool() {
    return readStorage('session', KEYS.SESSION_PDF, null);
  }

  function setPdfSchool(schoolObj) {
    if (!schoolObj) return clearPdfSchool();
    if (!schoolObj.id || String(schoolObj.id).indexOf('pdf:') !== 0) {
      schoolObj.id = 'pdf:' + Date.now();
    }
    writeStorage('session', KEYS.SESSION_PDF, schoolObj);
    updateContext({ selectedSchoolId: schoolObj.id, selectedSchoolName: schoolObj.name || '업로드 편제표' });
    return schoolObj;
  }

  function clearPdfSchool() {
    var cur = getContext();
    if (cur.selectedSchoolId && String(cur.selectedSchoolId).indexOf('pdf:') === 0) {
      updateContext({ selectedSchoolId: null, selectedSchoolName: '' });
    }
    removeStorage('session', KEYS.SESSION_PDF);
  }

  // ---- 진로 시나리오 관리 (최대 10개) ----
  function getScenarios() {
    return readStorage('local', KEYS.SCENARIOS, []);
  }

  function saveScenario(scenario) {
    var list = getScenarios();
    var id = scenario.id || ('scn_' + Date.now());
    var idx = list.findIndex(function (s) { return s.id === id; });
    var entry = Object.assign({}, scenario, {
      id: id,
      updatedAt: new Date().toISOString()
    });
    delete entry.memo;
    delete entry.memoText;
    if (idx >= 0) {
      list[idx] = entry;
    } else {
      if (list.length >= 10) list.pop();
      list.unshift(entry);
    }
    writeStorage('local', KEYS.SCENARIOS, list);
    updateContext({ activeScenarioId: id });
    return entry;
  }

  function duplicateScenario(id) {
    var list = getScenarios();
    var orig = list.find(function (s) { return s.id === id; });
    if (!orig) return null;
    if (list.length >= 10) list.pop();
    var copy = Object.assign({}, JSON.parse(JSON.stringify(orig)), {
      id: 'scn_' + Date.now(),
      title: orig.title + ' (사본)',
      updatedAt: new Date().toISOString()
    });
    list.unshift(copy);
    writeStorage('local', KEYS.SCENARIOS, list);
    return copy;
  }

  function deleteScenario(id) {
    var list = getScenarios().filter(function (s) { return s.id !== id; });
    writeStorage('local', KEYS.SCENARIOS, list);
    var memos = readStorage('local', KEYS.MEMOS, {});
    delete memos[id];
    writeStorage('local', KEYS.MEMOS, memos);
    var ctx = getContext();
    if (ctx.activeScenarioId === id) updateContext({ activeScenarioId: null });
    return list;
  }

  // ---- 상담 메모 (로컬 전용, 공유 URL 및 LLM 전송 배제) ----
  function getMemo(scenarioId) {
    var memos = readStorage('local', KEYS.MEMOS, {});
    return memos[scenarioId || 'default'] || '';
  }

  function setMemo(scenarioId, text) {
    var memos = readStorage('local', KEYS.MEMOS, {});
    memos[scenarioId || 'default'] = String(text || '');
    writeStorage('local', KEYS.MEMOS, memos);
  }

  // ---- 즐겨찾기(북마크) & 최근 조회 이력 ----
  function getBookmarks() {
    var bm = readStorage('local', KEYS.BOOKMARKS, null);
    return Object.assign({ schools: [], units: [] }, bm || {});
  }

  function toggleBookmark(kind, item) {
    if (!item || !item.id) return getBookmarks();
    var bm = getBookmarks();
    var listKey = kind === 'unit' ? 'units' : 'schools';
    var arr = Array.isArray(bm[listKey]) ? bm[listKey].slice() : [];
    var idx = arr.findIndex(function (x) { return x.id === item.id; });
    if (idx >= 0) {
      arr.splice(idx, 1);
    } else {
      arr.unshift({
        id: item.id,
        name: item.name || item.unitName || '',
        sub: item.sub || item.uniName || item.area || '',
        savedAt: new Date().toISOString()
      });
      if (arr.length > 20) arr = arr.slice(0, 20);
    }
    bm[listKey] = arr;
    writeStorage('local', KEYS.BOOKMARKS, bm);
    return bm;
  }

  function isBookmarked(kind, id) {
    var bm = getBookmarks();
    var arr = kind === 'unit' ? bm.units : bm.schools;
    return arr.some(function (x) { return x.id === id; });
  }

  function getRecent() {
    var rec = readStorage('local', KEYS.RECENT, null);
    return Object.assign({ schools: [], units: [] }, rec || {});
  }

  function pushRecent(kind, item) {
    if (!item || !item.id || String(item.id).indexOf('pdf:') === 0) return getRecent();
    var rec = getRecent();
    var listKey = kind === 'unit' ? 'units' : 'schools';
    var arr = (Array.isArray(rec[listKey]) ? rec[listKey] : []).filter(function (x) { return x.id !== item.id; });
    arr.unshift({
      id: item.id,
      name: item.name || item.unitName || '',
      sub: item.sub || item.uniName || item.area || '',
      viewedAt: new Date().toISOString()
    });
    if (arr.length > 8) arr = arr.slice(0, 8);
    rec[listKey] = arr;
    writeStorage('local', KEYS.RECENT, rec);
    return rec;
  }

  function renameScenario(id, newTitle) {
    var title = String(newTitle || '').trim();
    if (!title) return getScenarios();
    var list = getScenarios();
    var idx = list.findIndex(function (s) { return s.id === id; });
    if (idx >= 0) {
      list[idx] = Object.assign({}, list[idx], { title: title.slice(0, 60), updatedAt: new Date().toISOString() });
      writeStorage('local', KEYS.SCENARIOS, list);
    }
    return list;
  }

  function clearAllLocalData() {
    Object.keys(KEYS).forEach(function (k) {
      var key = KEYS[k];
      removeStorage('local', key);
      removeStorage('session', key);
    });
    memFallback.local = {};
    memFallback.session = {};
  }

  global.Store = {
    SLUG: SLUG,
    getContext: getContext,
    updateContext: updateContext,
    getSettings: getSettings,
    saveSettings: saveSettings,
    clearSecrets: clearSecrets,
    exportSettings: exportSettings,
    importSettings: importSettings,
    getPdfSchool: getPdfSchool,
    setPdfSchool: setPdfSchool,
    clearPdfSchool: clearPdfSchool,
    getScenarios: getScenarios,
    saveScenario: saveScenario,
    duplicateScenario: duplicateScenario,
    renameScenario: renameScenario,
    deleteScenario: deleteScenario,
    getMemo: getMemo,
    setMemo: setMemo,
    getBookmarks: getBookmarks,
    toggleBookmark: toggleBookmark,
    isBookmarked: isBookmarked,
    getRecent: getRecent,
    pushRecent: pushRecent,
    clearAllLocalData: clearAllLocalData
  };
})(window);
