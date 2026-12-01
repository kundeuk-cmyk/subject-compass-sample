/* 설정(API 키) 및 LLM 상담 브리핑
 *
 * S3 — 프롬프트 고도화 + 환각 검증
 *   FACT / RULES / TASK 3블록으로 사실을 고정하고, 응답 후
 *   ① FACTS에 없는 과목명 ② 수치(N/M) 불일치 ③ 금지 어휘를 검사해 화면에 표시한다.
 *   (자동 삭제는 하지 않는다 — 최종 판단은 사용자)
 * 키는 localStorage에만 저장되고 서버로 전송되지 않는다.
 */
(function (global) {
  'use strict';

  var esc = global.Util.esc;
  var AI = {};

  var PROMPT_VERSION = 'phase2b-1.0.0';

  /* 판정·평가 어휘 — DESIGN §2.3 */
  var BANNED = ['유리', '불리', '적합', '부적합', '추천', '우수', '합격 가능', '불합격', '안정권', '상향 지원', '하향 지원'];
  var NEGATION = /(않|아니|무관|금지|판정하지|판단하지|보장하지|계산하지|아님|없습니다)/;
  var GENERIC = ['국어', '수학', '영어', '사회', '과학', '역사', '지리', '윤리', '체육', '예술', '음악', '미술',
    '정보', '교양', '한문', '제2외국어', '기술·가정', '공통', '일반선택', '진로선택', '융합선택', '전문교과',
    '선택', '교과', '과목', '학교', '교육', '과정', '이수', '영역', '단위', '일반', '진로', '융합', '전문', '기술', '가정'];

  /* ---------------- 설정 드로어 ---------------- */
  function el(id) { return document.getElementById(id); }

  AI.openSettings = function () {
    var cfg = global.Store.getSettings();
    el('dataKey').value = cfg.dataKey || '';
    el('llmProvider').value = cfg.llmProvider || 'none';
    el('llmKey').value = cfg.llmKey || '';
    el('llmModel').value = cfg.llmModel || '';
    el('modelField').hidden = (cfg.llmProvider || 'none') === 'none';
    el('dataKeyStatus').textContent = cfg.dataKey ? '저장된 키가 있습니다.' : '';
    el('dataKeyStatus').className = 'set-status';
    el('llmKeyStatus').textContent = (cfg.llmProvider && cfg.llmProvider !== 'none' && cfg.llmKey)
      ? '저장됨: ' + cfg.llmProvider + (cfg.llmModel ? ' · ' + cfg.llmModel : '') : '';
    el('llmKeyStatus').className = 'set-status';
    el('drawerBackdrop').hidden = false;
    el('settingsDrawer').hidden = false;
  };

  AI.closeSettings = function () {
    el('drawerBackdrop').hidden = true;
    el('settingsDrawer').hidden = true;
  };

  AI.saveDataKey = function () {
    var v = el('dataKey').value.trim();
    global.Store.saveSettings({ dataKey: v });
    el('dataKeyStatus').textContent = v ? '저장했습니다. 이 브라우저에만 보관됩니다.' : '키를 지웠습니다.';
    el('dataKeyStatus').className = 'set-status ok';
    global.Util.toast('공공데이터 API 키를 저장했습니다');
  };

  AI.clearDataKey = function () {
    el('dataKey').value = '';
    global.Store.saveSettings({ dataKey: '' });
    el('dataKeyStatus').textContent = '초기화했습니다.';
    el('dataKeyStatus').className = 'set-status';
  };

  /* 학교알리미 OpenAPI 연결 테스트 (브라우저 직접 호출 — CORS로 막힐 수 있음) */
  AI.testDataKey = function () {
    var key = el('dataKey').value.trim();
    var st = el('dataKeyStatus');
    if (!key) {
      st.textContent = '먼저 인증키를 입력하세요.';
      st.className = 'set-status err';
      return;
    }
    var url = 'https://www.schoolinfo.go.kr/openApi.do?apiKey=' + encodeURIComponent(key) +
      '&apiType=09&sidoCode=1100000000&schulKndCode=04&pIndex=1&pSize=5';
    st.textContent = '요청 중…';
    st.className = 'set-status';

    var ctrl = new AbortController();
    var timer = setTimeout(function () { ctrl.abort(); }, 12000);

    fetch(url, { mode: 'cors', signal: ctrl.signal })
      .then(function (r) {
        clearTimeout(timer);
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.text();
      })
      .then(function (text) {
        var ok = /resultCode/i.test(text) && !/fail/i.test(text.slice(0, 200));
        st.innerHTML = ok
          ? '연결 성공 — 학교알리미 응답을 받았습니다. (학생 수 실시간 조회 사용 가능)'
          : '응답을 받았지만 정상 결과가 아닙니다: ' + esc(text.slice(0, 120));
        st.className = 'set-status ' + (ok ? 'ok' : 'err');
        if (ok) global.Store.saveSettings({ dataKey: key });
      })
      .catch(function (err) {
        clearTimeout(timer);
        var msg = err && err.name === 'AbortError' ? '응답 시간 초과(12초)' : (err && err.message) || '알 수 없는 오류';
        st.innerHTML = '브라우저에서 직접 호출이 차단되었습니다 — ' + esc(msg) +
          '<br>학교알리미 OpenAPI는 교차 출처(CORS) 요청을 허용하지 않습니다. 서버 없이 운영하는 구조라 ' +
          '<b>내장 공시 데이터(2026년 4월 기준)를 그대로 사용</b>합니다. 키는 저장해 두었다가, 프록시를 붙일 때 사용할 수 있습니다.';
        st.className = 'set-status err';
      });
  };

  AI.saveLlm = function () {
    var provider = el('llmProvider').value;
    var key = el('llmKey').value.trim();
    var model = el('llmModel').value.trim();
    if (provider !== 'none' && !key) {
      el('llmKeyStatus').textContent = '키를 입력하세요.';
      el('llmKeyStatus').className = 'set-status err';
      return;
    }
    global.Store.saveSettings({ llmProvider: provider, llmKey: key, llmModel: model });
    el('llmKeyStatus').textContent = provider === 'none' ? 'LLM 사용 안 함' : '저장했습니다. 결과 화면에서 브리핑을 만들 수 있습니다.';
    el('llmKeyStatus').className = 'set-status ok';
    global.Util.toast('LLM 설정을 저장했습니다');
    if (global.App && global.App.refreshAiButtons) global.App.refreshAiButtons();
  };

  AI.clearLlm = function () {
    el('llmKey').value = '';
    el('llmModel').value = '';
    el('llmProvider').value = 'none';
    el('modelField').hidden = true;
    global.Store.saveSettings({ llmProvider: 'none', llmKey: '', llmModel: '' });
    el('llmKeyStatus').textContent = '초기화했습니다.';
    el('llmKeyStatus').className = 'set-status';
    if (global.App && global.App.refreshAiButtons) global.App.refreshAiButtons();
  };

  AI.resetAll = function () {
    global.Store.clearAll();
    global.Util.toast('저장된 선택과 설정을 모두 지웠습니다');
    setTimeout(function () { location.reload(); }, 700);
  };

  /* ---------------- S3: 프롬프트 (FACT / RULES / TASK) ---------------- */
  var RULES = [
    'FACTS 블록에 없는 학교·모집단위·과목·수치·출처·날짜를 쓰지 않는다. 모르면 “확인되지 않음”이라고 쓴다.',
    'FACTS에 없는 과목명을 새로 만들지 않는다. 과목을 언급할 때는 FACTS에 적힌 표기를 그대로 쓴다.',
    '합격·불합격, 유리·불리, 적합·부적합, 추천, 우수 같은 판정·평가 표현을 쓰지 않는다. 이 서비스는 개설 여부와 보완 경로만 안내한다.',
    '권장과목은 필수 이수 조건이 아니며, 편성(편제)과 개설(실제 수강)은 다르다는 점을 밝힌다.',
    '충족 수는 FACTS의 N/M 값을 그대로 인용하고, 임의로 더하거나 비율로 바꾸지 않는다.',
    '부족 과목의 보완 경로는 공동교육과정·온라인학교(교실온닷 등)이며, 개설·신청 결과는 기관 공고 확인이 필요하다고 밝힌다.',
    '확인되지 않은 항목은 “직접 확인 필요”로 따로 모아 쓴다.'
  ];

  function buildFacts(facts) {
    var f = facts || {};
    var out = {
      promptVersion: PROMPT_VERSION,
      school: f.school,
      targets: (f.targets || []).map(function (t) {
        var o = {
          university: t.university,
          unit: t.unit,
          core: t.core ? { met: t.core.met, total: t.core.total } : undefined,
          recommended: t.recommended ? { met: t.recommended.met, total: t.recommended.total } : undefined,
          missingCount: t.missingCount
        };
        if (t.subjects) o.subjects = t.subjects;
        if (t.source) o.source = t.source;
        return o;
      })
    };
    if (f.common) out.common = f.common;
    return out;
  }
  AI.buildFacts = buildFacts;

  function buildPrompt(facts) {
    var payload = buildFacts(facts);
    return [
      '[FACTS]',
      JSON.stringify(payload, null, 1),
      '[/FACTS]',
      '',
      '[RULES]',
      RULES.map(function (r, i) { return (i + 1) + '. ' + r; }).join('\n'),
      '[/RULES]',
      '',
      '[TASK]',
      '위 FACT만 근거로, 고등학교 교육과정 담당 교사·학부모 상담에 바로 쓸 수 있는 한국어 브리핑을 6~10문장으로 작성하세요.',
      '아래 4개 절을 그대로 사용하세요.',
      '① 한 줄 요약 — 기준 학교와 희망 모집단위 수, 확보한 핵심·권장과목 수',
      '② 확인된 사실 — FACTS의 개설/택1 조건부/미개설 상태와 출처',
      '③ 부족 과목과 보완 경로 — 미개설 과목명과 공동교육과정·온라인학교 확인 방법',
      '④ 직접 확인이 필요한 항목 — 데이터 신뢰도 한계, 연도 대체, 그룹 정보 미확인 등',
      '마지막 줄에 “※ 권장과목은 필수 이수 조건이 아니며, 편성 ≠ 개설입니다.”를 그대로 쓰세요.',
      '[/TASK]'
    ].join('\n');
  }
  AI.buildPrompt = buildPrompt;
  AI.PROMPT_VERSION = PROMPT_VERSION;

  var SYSTEM_PROMPT = '당신은 고등학교 교육과정·대입 상담을 돕는 한국어 어시스턴트입니다. ' +
    '제공된 FACTS 블록 밖의 사실을 만들지 않고, 판정·평가 어휘를 쓰지 않으며, 없는 과목명을 지어내지 않습니다. ' +
    'RULES를 위반할 것 같으면 “확인되지 않음”이라고 답합니다.';

  /* ---------------- S3: 응답 검증 ---------------- */
  function knownSubjectKeys(facts) {
    var keys = {};
    var names = {};
    function add(name) {
      if (!name) return;
      var k = global.Match.keyOf(name);
      keys[k] = true;
      names[k] = name;
    }
    ((facts && facts.targets) || []).forEach(function (t) {
      (t.subjects || []).forEach(function (s) { add(s.name); });
    });
    return { keys: keys, names: names };
  }

  function sentences(text) {
    return String(text || '').split(/[.!?。]\s*|\n+/).filter(function (s) { return s.trim(); });
  }

  AI.validate = function (text, facts) {
    var out = { unknownSubjects: [], numbers: [], banned: [], checked: true };
    var t = String(text || '');
    if (!t) { out.checked = false; return out; }

    /* ① FACTS에 없는 과목명 */
    var known = knownSubjectKeys(facts);
    var catalog = (global.Data && global.Data.subjects && global.Data.subjects.subjects) || [];
    var cand = [];
    catalog.forEach(function (item) {
      if (!item || !item.name) return;
      if (GENERIC.indexOf(item.name) !== -1) return;
      if (!/[가-힣]/.test(item.name)) return;          /* 한글 없는 사전 오염 항목 제외 */
      if (!/^[가-힣A-Za-z]/.test(item.name)) return;   /* 숫자·기호로 시작하는 조각 제외 */
      if (String(item.name).replace(/\s/g, '').length < 2) return;
      if ((item.schools || 0) < 3) return;
      cand.push(item.name);
    });
    cand.sort(function (a, b) { return b.length - a.length; });
    var found = [];
    var consumed = t;
    cand.forEach(function (name) {
      if (found.length >= 8) return;
      if (consumed.indexOf(name) === -1) return;
      var k = global.Match.keyOf(name);
      if (known.keys[k]) return;
      /* FACTS에 있는 더 긴 과목명의 일부이면 제외 (예: '물리학' vs '물리학 실험') */
      var isPart = Object.keys(known.names).some(function (kk) { return kk.indexOf(k) === 0 || k.indexOf(kk) === 0; });
      if (isPart) return;
      if (found.indexOf(name) === -1) found.push(name);
    });
    out.unknownSubjects = found;

    /* ② 수치(N/M) 불일치 */
    var allowed = {};
    ((facts && facts.targets) || []).forEach(function (tg) {
      ['core', 'recommended'].forEach(function (kk) {
        var s = tg[kk];
        if (s && s.total) allowed[s.met + '/' + s.total] = true;
      });
    });
    if (facts && facts.common) {
      if (facts.common.coreTotal) allowed[facts.common.coreMet + '/' + facts.common.coreTotal] = true;
      if (facts.common.recTotal) allowed[facts.common.recMet + '/' + facts.common.recTotal] = true;
      if (facts.common.missing) allowed[facts.common.missing.length + '개'] = true;
    }
    var re = /(\d{1,2})\s*\/\s*(\d{1,2})/g, m;
    var seen = {};
    while ((m = re.exec(t)) !== null) {
      var pair = m[1] + '/' + m[2];
      if (seen[pair]) continue;
      seen[pair] = true;
      if (!allowed[pair]) out.numbers.push(m[0]);
    }

    /* ③ 금지 어휘 — 부정·고지 문장은 제외 */
    var sents = sentences(t);
    BANNED.forEach(function (w) {
      sents.forEach(function (s) {
        if (s.indexOf(w) === -1) return;
        if (NEGATION.test(s)) return;
        if (out.banned.indexOf(w) === -1) out.banned.push(w);
      });
    });

    return out;
  };

  AI.validateHtml = function (v) {
    if (!v || !v.checked) return '';
    var items = [];
    if (v.unknownSubjects.length) {
      items.push('<li><b>데이터에 없는 과목명</b> — ' + v.unknownSubjects.map(esc).join(', ') +
        ' <span class="muted">: FACTS에 없는 과목입니다. 문장을 지우지는 않았으니 원문과 대조하세요.</span></li>');
    }
    if (v.numbers.length) {
      items.push('<li><b>수치 확인 필요</b> — ' + v.numbers.map(esc).join(', ') +
        ' <span class="muted">: FACTS의 N/M 값과 다릅니다.</span></li>');
    }
    if (v.banned.length) {
      items.push('<li><b>판정 어휘</b> — ' + v.banned.map(esc).join(', ') +
        ' <span class="muted">: 이 서비스가 쓰지 않는 표현입니다. 다시 생성해 보세요.</span></li>');
    }
    if (!items.length) {
      return '<div class="ai-check ok"><b>검증 통과</b> — 미등장 과목·수치 불일치·판정 어휘 0건입니다.</div>';
    }
    return '<div class="ai-check"><b>응답 검증에서 확인이 필요합니다</b><ul>' + items.join('') + '</ul></div>';
  };

  function callOpenAI(cfg, prompt) {
    var model = cfg.llmModel || 'gpt-4o-mini';
    return fetch('https://api.openai.com/v1/chat/completions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + cfg.llmKey },
      body: JSON.stringify({
        model: model,
        temperature: 0.2,
        messages: [
          { role: 'system', content: SYSTEM_PROMPT },
          { role: 'user', content: prompt }
        ]
      })
    }).then(function (r) {
      if (!r.ok) return r.text().then(function (t) { throw new Error('OpenAI ' + r.status + ': ' + t.slice(0, 160)); });
      return r.json();
    }).then(function (j) {
      return {
        text: (j.choices && j.choices[0] && j.choices[0].message && j.choices[0].message.content) || '',
        model: j.model || model
      };
    });
  }

  function callGemini(cfg, prompt) {
    var model = cfg.llmModel || 'gemini-2.0-flash';
    var url = 'https://generativelanguage.googleapis.com/v1beta/models/' + encodeURIComponent(model) +
      ':generateContent?key=' + encodeURIComponent(cfg.llmKey);
    return fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        systemInstruction: { parts: [{ text: SYSTEM_PROMPT }] },
        contents: [{ role: 'user', parts: [{ text: prompt }] }]
      })
    }).then(function (r) {
      if (!r.ok) return r.text().then(function (t) { throw new Error('Gemini ' + r.status + ': ' + t.slice(0, 160)); });
      return r.json();
    }).then(function (j) {
      var c = j.candidates && j.candidates[0];
      var parts = c && c.content && c.content.parts || [];
      return { text: parts.map(function (p) { return p.text || ''; }).join('\n'), model: model };
    });
  }

  AI.lastText = '';
  AI.lastMeta = '';

  AI.openBriefing = function () {
    var facts = global.UI.briefFacts();
    document.getElementById('aiBackdrop').hidden = false;
    document.getElementById('aiModal').hidden = false;
    document.getElementById('aiCheck').innerHTML = '';
    var out = document.getElementById('aiOutput');
    if (!facts) {
      out.textContent = '학교와 희망 모집단위를 먼저 선택하세요.';
    } else {
      out.textContent = '브리핑 생성을 누르세요. FACT·RULES·TASK 구조의 프롬프트(' + PROMPT_VERSION + ')로 요청하고, 응답을 검증합니다.';
    }
    App_refresh();
  };

  function App_refresh() {
    if (global.App && global.App.refreshAiButtons) global.App.refreshAiButtons();
  }

  AI.runBriefing = function () {
    var cfg = global.Store.getSettings();
    var out = el('aiOutput');
    var check = el('aiCheck');
    var facts = global.UI.briefFacts();
    if (!facts) { out.textContent = '먼저 학교와 모집단위를 선택하세요.'; return; }
    if (cfg.llmProvider === 'none' || !cfg.llmKey) {
      out.textContent = '설정에서 LLM 제공자와 API 키를 먼저 저장하세요.';
      return;
    }
    out.textContent = '생성 중…';
    check.innerHTML = '';
    var prompt = buildPrompt(facts);
    var run = cfg.llmProvider === 'openai' ? callOpenAI(cfg, prompt) : callGemini(cfg, prompt);
    run.then(function (res) {
      var text = res.text || '';
      AI.lastText = text;
      out.textContent = text || '(빈 응답)';
      var v = AI.validate(text, facts);
      check.innerHTML = AI.validateHtml(v);
      var cfgNow = global.Store.getSettings();
      var model = res.model || cfgNow.llmModel || cfgNow.llmProvider;
      AI.lastMeta = '프롬프트 ' + PROMPT_VERSION + ' · 모델 ' + model;
      el('aiMeta').textContent = AI.lastMeta;
    }).catch(function (err) {
      out.textContent = '요청 실패: ' + (err && err.message ? err.message : err) +
        '\n\n키·모델명을 확인하세요. 브라우저에서 직접 호출이 차단된 경우(CORS) 서버 프록시가 필요합니다.';
      el('aiMeta').textContent = '프롬프트 ' + PROMPT_VERSION;
    });
  };

  global.AI = AI;
})(window);
