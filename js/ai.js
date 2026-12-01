/* 설정(API 키) 및 LLM 상담 브리핑 — 키는 localStorage에만 저장, 요청은 제공자에게 직접. */
(function (global) {
  'use strict';

  var esc = global.Util.esc;

  var AI = {};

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

  /* ---------------- 상담 브리핑 ---------------- */
  function buildPrompt(result) {
    var s = result.school;
    var unit = result.unit;
    var uni = global.Data.findUniversity(global.App.state.uniName);
    var lines = [];
    lines.push('다음은 고등학교 교육과정 편제와 대학 권장과목을 대조한 결과입니다. 학생·학부모 상담에 바로 쓸 수 있는 한국어 요약을 6~9개 문장으로 작성하세요.');
    lines.push('- 사실만 사용하고, 없는 내용을 만들지 마세요.');
    lines.push('- 개설/택1/미개설을 구분해 말하고, 미개설 과목의 보완 경로(공동교육과정·온라인학교)를 안내하세요.');
    lines.push('- 합격 가능성이나 내신 유불리는 판정하지 말고, "권장과목은 필수 이수 조건이 아니다"는 점을 밝히세요.');
    lines.push('');
    lines.push('[학교] ' + s.name + ' (' + s.subkind + ', ' + s.area + ' ' + (s.district || '') + ')');
    lines.push('[데이터 상태] ' + s.dataStatus + (s.reason ? ' — ' + s.reason : ''));
    var st = s.students || {};
    if (st['1학년'] || st['2학년'] || st['3학년']) {
      lines.push('[학년별 학생 수] 1학년 ' + (st['1학년'] || '-') + '명, 2학년 ' + (st['2학년'] || '-') + '명, 3학년 ' + (st['3학년'] || '-') + '명');
    }
    lines.push('[대학·모집단위] ' + (uni ? uni.name : '') + ' ' + (unit.unit || ''));
    lines.push('[핵심과목] ' + result.core.map(function (x) {
      return x.label + '(' + (x.status === 'open' ? '개설' : x.status === 'cond' ? '택1 조건부' : '미개설') + ')';
    }).join(', '));
    if (result.rec.length) {
      lines.push('[권장과목] ' + result.rec.map(function (x) {
        return x.label + '(' + (x.status === 'open' ? '개설' : x.status === 'cond' ? '택1 조건부' : '미개설') + ')';
      }).join(', '));
    }
    if (unit.note) lines.push('[자료집 비고] ' + unit.note);
    return lines.join('\n');
  }

  function callOpenAI(cfg, prompt) {
    var model = cfg.llmModel || 'gpt-4o-mini';
    return fetch('https://api.openai.com/v1/chat/completions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + cfg.llmKey },
      body: JSON.stringify({
        model: model,
        temperature: 0.3,
        messages: [
          { role: 'system', content: '당신은 고등학교 교육과정·대입 상담을 돕는 한국어 어시스턴트입니다.' },
          { role: 'user', content: prompt }
        ]
      })
    }).then(function (r) {
      if (!r.ok) return r.text().then(function (t) { throw new Error('OpenAI ' + r.status + ': ' + t.slice(0, 160)); });
      return r.json();
    }).then(function (j) {
      return (j.choices && j.choices[0] && j.choices[0].message && j.choices[0].message.content) || '';
    });
  }

  function callGemini(cfg, prompt) {
    var model = cfg.llmModel || 'gemini-2.0-flash';
    var url = 'https://generativelanguage.googleapis.com/v1beta/models/' + encodeURIComponent(model) +
      ':generateContent?key=' + encodeURIComponent(cfg.llmKey);
    return fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ contents: [{ parts: [{ text: prompt }] }] })
    }).then(function (r) {
      if (!r.ok) return r.text().then(function (t) { throw new Error('Gemini ' + r.status + ': ' + t.slice(0, 160)); });
      return r.json();
    }).then(function (j) {
      var c = j.candidates && j.candidates[0];
      var parts = c && c.content && c.content.parts || [];
      return parts.map(function (p) { return p.text || ''; }).join('\n');
    });
  }

  AI.runBriefing = function () {
    var cfg = global.Store.getSettings();
    var out = el('aiOutput');
    var result = global.App.state.result;
    if (!result) { out.textContent = '먼저 학교와 모집단위를 선택하세요.'; return; }
    if (cfg.llmProvider === 'none' || !cfg.llmKey) {
      out.textContent = '설정에서 LLM 제공자와 API 키를 먼저 저장하세요.';
      return;
    }
    out.textContent = '생성 중…';
    var prompt = buildPrompt(result);
    var run = cfg.llmProvider === 'openai' ? callOpenAI(cfg, prompt) : callGemini(cfg, prompt);
    run.then(function (text) {
      out.textContent = text || '(빈 응답)';
    }).catch(function (err) {
      out.textContent = '요청 실패: ' + (err && err.message ? err.message : err) +
        '\n\n키·모델명을 확인하세요. 브라우저에서 직접 호출이 차단된 경우(CORS) 서버 프록시가 필요합니다.';
    });
  };

  global.AI = AI;
})(window);
