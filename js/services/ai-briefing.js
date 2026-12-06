(function (global) {
  'use strict';

  /**
   * W4-01 / W5-04: 선택적 LLM 상담 브리핑 서비스 (UMD/IIFE — Node Mock 검증 지원).
   * - 사용자 명시적 동의(consentGiven: true) 필수
   * - 프롬프트 생성 시 상담 메모(memo, memoText, freeText, notes) 및 API 키를 완전히 제거
   * - S3 응답 검증: FACTS 미등장 과목, N/M 수치 불일치, 금지 어휘 자동 검출·차단
   */
  var BANNED = ['유리', '불리', '적합', '부적합', '추천', '우수', '합격 가능', '합격 예측', '불합격', '당락', '안정권', '상향 지원', '하향 지원'];
  var NEGATION = /(않|아니|무관|금지|판정하지|판단하지|보장하지|계산하지|아님|없습니다)/;

  var SYSTEM_PROMPT = '당신은 고등학교 교육과정·대입 상담을 돕는 한국어 어시스턴트입니다. ' +
    '제공된 FACTS 블록 밖의 사실을 만들지 않고, 합격 예측·순위·판정 어휘를 쓰지 않으며, 없는 과목명을 지어내지 않습니다.';

  function sanitizeFacts(rawFacts) {
    var clone = JSON.parse(JSON.stringify(rawFacts || {}));
    delete clone.memo;
    delete clone.memoText;
    delete clone.localMemo;
    delete clone.freeText;
    delete clone.notes;
    delete clone.apiKey;
    delete clone.llmKey;
    delete clone.dataKey;
    if (Array.isArray(clone.targets)) {
      clone.targets = clone.targets.map(function (t) {
        var c = Object.assign({}, t);
        delete c.memo;
        delete c.freeText;
        return c;
      });
    }
    return clone;
  }

  function buildPrompt(rawFacts) {
    var safe = sanitizeFacts(rawFacts);
    return [
      '[FACTS]',
      JSON.stringify(safe, null, 2),
      '[/FACTS]',
      '[RULES]',
      '1. FACTS 안의 학교, 과목명, 수치만 인용하세요.',
      '2. 합격 예측, 당락, 추천, 적합, 우수, 유리, 불리 표현을 쓰지 마세요.',
      '3. 확인 불가 항목은 임의 추정하지 말고 그대로 안내하세요.',
      '[/RULES]',
      '[TASK]',
      '위 FACTS만 바탕으로 6문장 내외의 사실 중심 상담 요약 브리핑을 작성하세요.',
      '[/TASK]'
    ].join('\n');
  }

  function validateResponse(text, facts) {
    var out = { ok: true, unknownSubjects: [], numbers: [], banned: [] };
    var t = String(text || '');
    if (!t.trim()) return { ok: false, unknownSubjects: [], numbers: [], banned: ['빈 응답'] };

    // 1. N/M 비율 검증
    var allowed = {};
    ((facts && facts.targets) || []).forEach(function (tg) {
      if (tg.coreSummary && tg.coreSummary.total != null) {
        allowed[tg.coreSummary.offeredConfirmed + '/' + tg.coreSummary.total] = true;
      }
      if (tg.recSummary && tg.recSummary.total != null) {
        allowed[tg.recSummary.offeredConfirmed + '/' + tg.recSummary.total] = true;
      }
      if (tg.core && tg.core.total != null) allowed[tg.core.met + '/' + tg.core.total] = true;
      if (tg.recommended && tg.recommended.total != null) allowed[tg.recommended.met + '/' + tg.recommended.total] = true;
    });
    var re = /(\d{1,2})\s*\/\s*(\d{1,2})/g;
    var m;
    while ((m = re.exec(t)) !== null) {
      var pair = m[1] + '/' + m[2];
      if (!allowed[pair] && out.numbers.indexOf(pair) === -1) out.numbers.push(pair);
    }

    // 2. 금지 어휘 검사 (부정 문맥 제외)
    var sents = t.split(/[.!?。]\s*|\n+/).filter(Boolean);
    BANNED.forEach(function (w) {
      sents.forEach(function (s) {
        if (s.indexOf(w) !== -1 && !NEGATION.test(s) && out.banned.indexOf(w) === -1) {
          out.banned.push(w);
        }
      });
    });

    // 3. FACTS 밖 가상 과목명 언급 확인 (knownSubjectsWhitelist 제공 시)
    var catalog = (facts && facts.subjectCatalog) || [];
    var allowedNames = {};
    ((facts && facts.targets) || []).forEach(function (tg) {
      (tg.core || []).concat(tg.rec || []).concat(tg.subjects || []).forEach(function (x) {
        if (typeof x === 'string') allowedNames[x.replace(/\s+/g, '')] = true;
        else if (x && (x.name || x.label || x.matchedName)) {
          if (x.name) allowedNames[x.name.replace(/\s+/g, '')] = true;
          if (x.label) allowedNames[x.label.replace(/\s+/g, '')] = true;
          if (x.matchedName) allowedNames[x.matchedName.replace(/\s+/g, '')] = true;
        }
      });
    });
    catalog.forEach(function (subName) {
      var compact = String(subName || '').replace(/\s+/g, '');
      if (compact.length < 3 || allowedNames[compact]) return;
      if (t.indexOf(subName) !== -1 && out.unknownSubjects.indexOf(subName) === -1) {
        out.unknownSubjects.push(subName);
      }
    });

    out.ok = out.unknownSubjects.length === 0 && out.numbers.length === 0 && out.banned.length === 0;
    return out;
  }

  function requestBriefing(opts) {
    opts = opts || {};
    if (!opts.consentGiven) {
      return Promise.reject(new Error('외부 LLM 전송 동의가 필요합니다.'));
    }
    var provider = opts.provider || 'openai';
    if (provider !== 'openai' && provider !== 'gemini') {
      return Promise.reject(new Error('지원되지 않는 LLM 제공자입니다: ' + provider));
    }
    if (!opts.apiKey) {
      return Promise.reject(new Error('세션 API 키가 설정되지 않았습니다.'));
    }
    var fetchFn = opts.fetchImpl || (typeof fetch !== 'undefined' ? fetch : null);
    if (!fetchFn) {
      return Promise.reject(new Error('fetch 함수를 사용할 수 없습니다.'));
    }
    var prompt = buildPrompt(opts.facts);
    var model = opts.model || (provider === 'openai' ? 'gpt-4o-mini' : 'gemini-2.0-flash');

    var p;
    if (provider === 'openai') {
      p = fetchFn('https://api.openai.com/v1/chat/completions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + opts.apiKey },
        body: JSON.stringify({
          model: model,
          temperature: 0.2,
          messages: [
            { role: 'system', content: SYSTEM_PROMPT },
            { role: 'user', content: prompt }
          ]
        })
      }).then(function (r) {
        if (!r.ok) throw new Error('OpenAI HTTP ' + r.status);
        return r.json();
      }).then(function (j) {
        return {
          text: (j.choices && j.choices[0] && j.choices[0].message && j.choices[0].message.content) || '',
          model: j.model || model
        };
      });
    } else {
      var url = 'https://generativelanguage.googleapis.com/v1beta/models/' + encodeURIComponent(model) +
        ':generateContent?key=' + encodeURIComponent(opts.apiKey);
      p = fetchFn(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          systemInstruction: { parts: [{ text: SYSTEM_PROMPT }] },
          contents: [{ parts: [{ text: prompt }] }],
          generationConfig: { temperature: 0.2 }
        })
      }).then(function (r) {
        if (!r.ok) throw new Error('Gemini HTTP ' + r.status);
        return r.json();
      }).then(function (j) {
        var c = j.candidates && j.candidates[0] && j.candidates[0].content && j.candidates[0].content.parts;
        return { text: (c && c[0] && c[0].text) || '', model: model };
      });
    }

    return p.then(function (res) {
      var validation = validateResponse(res.text, opts.facts);
      return {
        provider: provider,
        model: res.model,
        promptSent: prompt,
        text: res.text,
        validation: validation
      };
    });
  }

  var AiBriefing = {
    BANNED: BANNED.slice(),
    sanitizeFacts: sanitizeFacts,
    buildPrompt: buildPrompt,
    validateResponse: validateResponse,
    requestBriefing: requestBriefing
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = AiBriefing;
  } else {
    global.AiBriefing = AiBriefing;
  }
})(typeof window !== 'undefined' ? window : globalThis);
