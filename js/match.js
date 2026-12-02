/* 매칭 엔진 — 과목명 정규화 + 개설/택1/미개설 판정 */
(function (global) {
  'use strict';

  var ROMAN = { 'Ⅰ': '1', 'Ⅱ': '2', 'Ⅲ': '3', 'Ⅳ': '4', 'Ⅴ': '5', 'Ⅵ': '6', 'ⅰ': '1', 'ⅱ': '2' };

  /* 실제 편제표와 대학 자료집의 표기 차이를 흡수하는 별칭 */
  var ALIAS = {
    '물리학1': '물리학', '물리학2': '물리학',
    '화학1': '화학', '화학2': '화학',
    '생명과학1': '생명과학', '생명과학2': '생명과학',
    '지구과학1': '지구과학', '지구과학2': '지구과학',
    '과학탐구실험': '과학탐구실험1',
    '사회문화': '사회와문화',
    '생활과윤리': '현대사회와윤리',
    '한국지리': '한국지리탐구',
    '세계지리': '세계시민과지리',
    '동아시아사': '동아시아역사기행',
    '경제수학': '경제수학'
  };

  function stripParen(s) {
    return String(s || '').replace(/[\[\(（][^\]\)）]*[\]\)）]/g, ' ');
  }

  function norm(name) {
    var s = stripParen(name);
    s = s.replace(/[\u00a0\u3000]/g, ' ');
    s = s.replace(/[ⅠⅡⅢⅣⅤⅥⅰⅱ]/g, function (m) { return ROMAN[m] || m; });
    s = s.replace(/[·ㆍ•]/g, '');
    s = s.replace(/\s+/g, '');
    s = s.replace(/[,\-–—]/g, '');
    return s.trim();
  }

  function keyOf(name) {
    var k = norm(name);
    return ALIAS[k] || k;
  }

  function gradeLabel(grades) {
    if (!grades || !grades.length) return '';
    return grades.map(function (g) { return g + '학년'; }).join('·');
  }

  /* 교과군 단위 표기('과학', '제2외국어/한문')를 학교 개설 과목군으로 판정 */
  var GROUPS = {
    '제2외국어': ['독일어', '프랑스어', '스페인어', '일본어', '중국어', '러시아어', '아랍어', '베트남어', '한문', '이탈리아어'],
    '과학': ['물리학', '화학', '생명과학', '지구과학', '역학과에너지', '전자기와양자', '물질과에너지',
             '화학반응의세계', '세포와물질대사', '생물의유전', '행성과우주', '지구시스템과학', '과학사',
             '생활과학탐구', '기후변화와', '융합과학탐구', '과학과제연구', '데이터과학', '과학의역사와문화'],
    '수학': ['대수', '미적분', '기하', '확률과통계', '인공지능수학', '실용수학', '수학과문화',
             '수학과제탐구', '경제수학', '직무수학'],
    '국어': ['국어', '문학', '독서', '화법', '작문', '매체', '언어', '토론', '논술', '고전', '한국어'],
    '영어': ['영어', '영미', '영문'],
    '사회': ['사회', '경제', '정치', '법', '문화', '시민', '도시', '금융', '국제', '민주'],
    '역사': ['역사', '세계사', '한국사', '동아시아'],
    '지리': ['지리', '여행지리', '도시의미래'],
    '윤리': ['윤리', '사상', '철학', '종교'],
    '예술': ['음악', '미술', '연극', '무용', '영화', '사진'],
    '체육': ['체육', '운동', '스포츠'],
    '정보': ['정보', '소프트웨어', '인공지능기초', '프로그래밍', '데이터과학'],
    '교양': ['교양', '진로와직업', '논리와사고', '교육의이해', '한문']
  };

  function groupMatch(groupName, school) {
    var kws = GROUPS[groupName];
    if (!kws) return null;
    var hits = [];
    Object.keys(school._subjKeys).forEach(function (k) {
      if (kws.some(function (kw) { return k.indexOf(kw.replace(/\s/g, '')) !== -1; })) {
        hits.push(school._subjKeys[k]);
      }
    });
    if (!hits.length) return null;
    var cond = hits.every(function (h) { return h.conditional; });
    return {
      name: groupName + ' 교과 개설 과목',
      status: cond ? 'cond' : 'open',
      grades: [],
      conditional: cond,
      examples: hits.slice(0, 4).map(function (h) { return h.name; })
    };
  }

  /* 대학 모집단위의 과목 토큰 → 판정 */
  function judgeToken(token, school) {
    var alternatives = String(token).split(/[\/]/).map(function (t) { return t.trim(); }).filter(Boolean);
    if (!alternatives.length) alternatives = [token];

    var results = alternatives.map(function (alt) {
      var found = school._subjKeys[keyOf(alt)];
      if (!found) {
        var g = groupMatch(String(alt).replace(/\s/g, ''), school);
        if (g) return g;
      }
      if (!found) {
        /* 표기 차이 보정: 공백/로마숫자 제거 후 접두 일치 탐색 */
        var k = keyOf(alt);
        var hit = null;
        Object.keys(school._subjKeys).some(function (sk) {
          if (sk === k) { hit = school._subjKeys[sk]; return true; }
          if (k.length >= 3 && (sk.indexOf(k) === 0 || k.indexOf(sk) === 0)) { hit = school._subjKeys[sk]; return true; }
          return false;
        });
        found = hit;
      }
      if (!found) return { name: alt, status: 'none', grades: [], conditional: false };
      return {
        name: found.name,
        status: found.conditional ? 'cond' : 'open',
        grades: found.grades || [],
        conditional: !!found.conditional
      };
    });

    var order = { open: 0, cond: 1, none: 2 };
    var best = results.slice().sort(function (a, b) { return order[a.status] - order[b.status]; })[0];
    return {
      label: token,
      examples: best.examples || null,
      name: best.name,
      status: best.status,
      grades: best.grades,
      conditional: best.conditional,
      alternatives: results.length > 1 ? results : null
    };
  }

  function judgeList(list, school) {
    return (list || []).map(function (t) { return judgeToken(t, school); });
  }

  function summarize(list) {
    var open = 0, cond = 0, none = 0;
    list.forEach(function (x) {
      if (x.status === 'open') open++;
      else if (x.status === 'cond') cond++;
      else none++;
    });
    return { total: list.length, open: open, cond: cond, none: none, met: open + cond };
  }

  function match(school, unit) {
    var core = judgeList(unit.coreSubjects, school);
    var rec = judgeList(unit.recSubjects, school);
    /* B-05 — 모집단위의 정형 개수 조건을 '이 학교 개설 과목' 기준으로 판정 */
    var conds = [];
    if (global.Condition) {
      conds = global.Condition.judgeUnit(unit, global.Condition.schoolPool(school));
    }
    return {
      school: school,
      unit: unit,
      core: core,
      rec: rec,
      conds: conds,
      condSum: global.Condition ? global.Condition.summary(conds) : null,
      coreSum: summarize(core),
      recSum: summarize(rec),
      totalSum: summarize(core.concat(rec))
    };
  }

  /* 미개설 과목 보완 경로 안내 */
  function supplementFor(subjectName, school) {
    var area = school && school.area === '경기' ? '경기' : '서울';
    return {
      title: subjectName,
      lines: [
        '공동교육과정(거점형·연합형): 인근 학교와 함께 개설하는 과목으로, 소속 학교 교육과정 담당 교사에게 신청합니다.',
        area + ' 온라인학교: 원격으로 개설되는 진로·융합 선택과목을 이수할 수 있습니다(소속 학교 승인 필요).',
        '학교 밖 교육(대학·공공기관 연계) 및 교육지원청 단위 개설 강좌도 확인해 보세요.'
      ]
    };
  }

  /* 상위 10% = 5등급제 1등급 예상 인원(상한 추정) */
  function firstGradeEstimate(n) {
    if (!n || isNaN(n)) return null;
    return Math.max(1, Math.round(n * 0.1));
  }

  /* ---- PDF 텍스트에서 과목명 추출 ---- */
  function extractSubjectsFromText(text, catalog) {
    var t = String(text || '').replace(/\s+/g, ' ');
    var flat = t.replace(/ /g, '');
    var found = [];
    var seen = {};
    (catalog || []).forEach(function (item) {
      var nm = item.name;
      var key = keyOf(nm);
      if (!key || seen[key]) return;
      var n = nm.replace(/\s+/g, '');
      if (n.length < 2) return;
      var idx = flat.indexOf(n);
      if (idx === -1) return;
      seen[key] = true;
      /* 앞뒤 문맥에서 학기 표기 추정 */
      var before = t.indexOf(nm) > 0 ? t.slice(Math.max(0, t.indexOf(nm) - 30), t.indexOf(nm)) : '';
      var grades = [];
      var gm = before.match(/([123])\s*학기\s*$/);
      if (gm) grades = [Math.ceil(Number(gm[1]) / 2)];
      found.push({
        name: nm,
        key: key,
        gua: item.gua || '기타',
        grades: grades,
        conditional: /택\s*\d/.test(before)
      });
    });
    return found;
  }

  global.Match = {
    norm: norm,
    keyOf: keyOf,
    gradeLabel: gradeLabel,
    match: match,
    judgeToken: judgeToken,
    supplementFor: supplementFor,
    firstGradeEstimate: firstGradeEstimate,
    extractSubjectsFromText: extractSubjectsFromText
  };
})(window);
