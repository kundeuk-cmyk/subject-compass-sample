/* B-05 — 모집단위 이수 조건의 개수 판정 엔진
 *
 * 자료집·입학처 원문의 조건 문구 중 '정형 패턴'만 구조화한다.
 *   · "과학 진로선택 3과목 이상"            → 과학 교과 진로선택 과목 3개 이상
 *   · "과학 교과 권장 과목 중 2과목 이상"    → 권장 목록 중 과학 과목 2개 이상
 *   · "(역학과 에너지, 전자기와 양자 중 1과목)" → 제시 과목 중 1개 이상
 *   · "물리학 과목 1과목 이상"               → 물리학 계열 과목 1개 이상
 *   · "3과목 이상(위계에 맞게)"              → 제시 과목 전체 중 3개 이상
 *   · "총 12학점 이상"                       → 학점 기준(과목별 학점 미확인) → 개별 확인
 * 그 밖의 서술형 문구는 추측하지 않고 kind:'manual' 로 남겨 원문 그대로 보여 준다.
 *
 * 판정은 '요건 충족 여부'만 계산하며 합격·유불리·당락과 무관하다.
 */
(function (global) {
  'use strict';

  var M = global.Match;

  /* 교과(군) 판정용 키워드 — 학교 편제표의 gua 를 우선 쓰고, 없을 때만 정확한 과목 키워드 보정 */
  var GROUP_KW = {
    '과학': ['물리학', '화학', '생명과학', '지구과학', '물리학1', '물리학2', '화학1', '화학2', '생명과학1', '생명과학2', '지구과학1', '지구과학2',
             '역학과에너지', '전자기와양자', '물질과에너지', '화학반응의세계',
             '세포와물질대사', '생물의유전', '행성우주과학', '행성과우주', '지구시스템과학', '과학사', '생활과학탐구', '과학과제연구',
             '융합과학탐구', '기후변화와환경생태', '과학의역사와문화', '과학탐구실험', '과학탐구실험1', '과학탐구실험2', '통합과학', '통합과학1', '통합과학2',
             '물리학실험', '화학실험', '생명과학실험', '지구과학실험', '고급물리학', '고급화학', '고급생명과학', '고급지구과학', '생활과과학'],
    '수학': ['공통수학1', '공통수학2', '공통수학', '대수', '미적분1', '미적분2', '미적분', '수학1', '수학2', '기하', '확률과통계', '경제수학', '인공지능수학', '실용수학', '수학과제탐구',
             '실용통계', '수학과문화', '직무수학', '이산수학', '고급수학1', '고급수학2', '고급수학', '심화수학1', '심화수학2', '심화수학', '고급대수', '고급미적분'],
    '국어': ['공통국어1', '공통국어2', '공통국어', '화법과언어', '독서와작문', '문학', '독서', '주제탐구독서', '문학과영상', '직무의사소통', '독서토론과글쓰기', '매체의사소통', '언어생활탐구', '언어와매체', '화법과작문', '심화국어', '실용국어', '고전읽기'],
    '영어': ['공통영어1', '공통영어2', '공통영어', '영어1', '영어2', '영어', '영어독해와작문', '진로영어', '영미문학읽기', '영어발표와토론', '심화영어', '심화영어독해와작문', '직무영어', '미디어영어', '세계문화와영어', '실생활영어회화', '실용영어', '영어권문화', '영어회화'],
    '사회': ['통합사회1', '통합사회2', '통합사회', '세계시민과지리', '세계사', '사회와문화', '현대사회와윤리', '한국지리탐구', '도시의미래탐구', '동아시아역사기행', '법과사회', '정치', '경제', '윤리와사상', '인문학과윤리', '국제관계의이해', '국제정치', '국제경제', '사회과제연구', '고전과윤리', '여행지리', '역사로탐구하는현대세계', '사회문제탐구', '금융과경제생활', '윤리문제탐구', '기후변화와지속가능한세계', '한국지리', '세계지리', '동아시아사', '정치와법', '사회문화', '생활과윤리'],
    '한국사': ['한국사', '한국사1', '한국사2'],
    '제2외국어': ['독일어', '프랑스어', '스페인어', '일본어', '중국어', '러시아어', '아랍어', '베트남어', '한문', '이탈리아어']
  };

  /* 2022·2015 개정 교육과정 진로선택 과목 화이트리스트 (융합선택·교양·체육 오합산 원천 차단) */
  var JINRO_KEYS = {};
  [
    /* 국어 */ '주제탐구독서', '문학과영상', '직무의사소통', '심화국어', '고전읽기',
    /* 수학 */ '기하', '미적분2', '경제수학', '인공지능수학', '직무수학', '심화수학1', '심화수학2', '고급수학1', '고급수학2', '고급대수', '고급미적분',
    /* 영어 */ '영미문학읽기', '영어발표와토론', '심화영어', '심화영어독해와작문', '직무영어', '진로영어',
    /* 사회 */ '한국지리탐구', '도시의미래탐구', '동아시아역사기행', '법과사회', '정치', '경제', '윤리와사상', '인문학과윤리', '국제관계의이해', '국제정치', '국제경제', '사회과제연구', '고전과윤리',
    /* 과학 */ '역학과에너지', '전자기와양자', '물질과에너지', '화학반응의세계', '세포와물질대사', '생물의유전', '지구시스템과학', '행성우주과학', '행성과우주', '과학사', '과학과제연구', '생활과과학',
    '물리학2', '화학2', '생명과학2', '지구과학2', '물리학실험', '화학실험', '생명과학실험', '지구과학실험', '고급물리학', '고급화학', '고급생명과학', '고급지구과학'
  ].forEach(function (k) { JINRO_KEYS[k] = 1; });

  /* 공통·필수 과목은 '선택과목 개수' 판정에서 세지 않는다(모든 학생이 이수하므로 변별력이 없음) */
  var COMMON_ONLY = {};
  ['공통수학1', '공통수학2', '기본수학1', '기본수학2', '공통국어1', '공통국어2', '공통영어1', '공통영어2',
   '통합사회1', '통합사회2', '통합과학1', '통합과학2', '통합과학', '과학탐구실험1', '과학탐구실험2',
   '과학탐구실험', '통합과학탐구실험', '한국사1', '한국사2', '한국사'
  ].forEach(function (k) { COMMON_ONLY[k] = 1; });

  /* 계열(물리학·화학·생명과학·지구과학) — "물리학 과목 1과목 이상" 같은 문구용 */
  var FAMILY = {
    '물리학': ['물리학', '역학과에너지', '전자기와양자'],
    '화학': ['화학', '물질과에너지', '화학반응의세계'],
    '생명과학': ['생명과학', '세포와물질대사', '생물의유전'],
    '지구과학': ['지구과학', '지구시스템과학', '행성우주과학', '행성과우주']
  };

  var GROUP_RE = /(?:^|[\s,·\(（\[\]:])(과학|수학|사회|국어|영어|제2외국어|한국사)(?=\s|교과|의|과목|$|[,·\)）])/;

  function cleanName(s) {
    return String(s || '')
      .replace(/[“”"'‘’\[\]]/g, '')
      .replace(/^[\s\-–—·•,]+|[\s\-–—·•,]+$/g, '')
      .replace(/\s*(포함|이수|권장|과목|중|이상)$/g, '')
      .trim();
  }

  function isSubjectLike(name) {
    var s = String(name || '').trim();
    if (s.length < 2 || s.length > 20) return false;
    if (/^\d+$/.test(s)) return false;
    if (/(일반|진로|융합)\s*선택/.test(s)) return false;
    if (/(교과|과목|군\)|이상|위계)/.test(s)) return false;
    if (/^(및|또는|과|와)$/.test(s)) return false;
    var k = M.keyOf(s);
    return !!k && k.length >= 2;
  }

  function splitNames(s) {
    return String(s || '')
      .split(/[,·/、]|또는/)
      .map(cleanName)
      .filter(isSubjectLike);
  }

  function uniq(arr) {
    var seen = {}, out = [];
    (arr || []).forEach(function (x) {
      var k = M.keyOf(x);
      if (!k || seen[k]) return;
      seen[k] = 1;
      out.push(x);
    });
    return out;
  }

  function groupOf(name, gua) {
    var g = String(gua || '');
    if (GROUP_KW[g]) return g;
    if (g.indexOf('제2외국어') !== -1 || g.indexOf('한문') !== -1) return '제2외국어';
    if (g.indexOf('체육') !== -1 || g.indexOf('예술') !== -1) return '체육·예술';
    if (g.indexOf('교양') !== -1 || g.indexOf('기술') !== -1 || g.indexOf('정보') !== -1) return '기술·가정/정보/교양';
    if (g.indexOf('과학') !== -1) return '과학';
    if (g.indexOf('수학') !== -1) return '수학';
    if (g.indexOf('국어') !== -1) return '국어';
    if (g.indexOf('영어') !== -1) return '영어';
    if (g.indexOf('사회') !== -1) return '사회';
    var k = M.norm ? M.norm(name) : M.keyOf(name);
    var keys = Object.keys(GROUP_KW);
    for (var i = 0; i < keys.length; i++) {
      var kws = GROUP_KW[keys[i]];
      for (var j = 0; j < kws.length; j++) {
        if (k === kws[j] || (kws[j].length >= 4 && k.indexOf(kws[j]) !== -1)) return keys[i];
      }
    }
    return '기타';
  }

  function inFamily(name, fam) {
    var k = M.keyOf(name);
    return (FAMILY[fam] || []).some(function (f) { return k === f; });
  }

  function isJinro(name) {
    var k = M.norm ? M.norm(name) : M.keyOf(name);
    return !!k && !!JINRO_KEYS[k];
  }

  /* 괄호 안 문구인지 — 괄호 안 조건은 parseParen 이 한 번만 처리한다 */
  function insideParen(text, idx) {
    var open = 0;
    for (var i = 0; i < idx; i++) {
      var ch = text.charAt(i);
      if (ch === '(' || ch === '（') open++;
      else if ((ch === ')' || ch === '）') && open > 0) open--;
    }
    return open > 0;
  }

  /* ---------- 조건 생성 ---------- */

  function groupCond(n, group, scope, raw, source) {
    return {
      kind: 'count', mode: 'group', n: n, group: group, scope: scope || '',
      label: group + (scope === '진로선택' ? ' 진로선택' : scope === '권장' ? ' 권장과목' : ' 교과') + ' ' + n + '과목 이상',
      raw: raw, source: source
    };
  }

  function listCond(n, list, label, raw, source) {
    return {
      kind: 'count', mode: 'list', n: n, list: uniq(list), label: label || ('제시 과목 중 ' + n + '과목 이상'),
      raw: raw, source: source
    };
  }

  function familyCond(n, fams, raw, source) {
    return {
      kind: 'count', mode: 'family', n: n, families: fams,
      label: fams.join('·') + ' 계열 ' + n + '과목 이상', raw: raw, source: source
    };
  }

  function manualCond(raw, source, kind) {
    return { kind: kind || 'manual', n: null, raw: raw, source: source, label: '개별 확인' };
  }

  /* ---------- 파싱 ---------- */

  function tokensObj(unit) {
    function names(list) {
      return uniq((list || []).map(function (t) { return String(t).split('/')[0].trim(); }).filter(isSubjectLike));
    }
    var core = names(unit && unit.coreSubjects);
    var rec = names(unit && unit.recSubjects);
    return { core: core, rec: rec, all: uniq(core.concat(rec)) };
  }

  function filterGroup(names, group) {
    return uniq((names || []).filter(function (n) { return groupOf(n, '') === group; }));
  }

  function parseText(raw, tokens, source) {
    var text = String(raw || '').replace(/\s+/g, ' ').trim();
    if (!text || text === '-' || text === '–') return [];
    tokens = tokens || { core: [], rec: [], all: [] };

    /* ① 학점 기준 — 과목별 학점 데이터가 없어 자동 판정하지 않는다 */
    if (/(\d+)\s*학점\s*이상/.test(text)) return [manualCond(text, source, 'credits')];

    /* ② "… 관련 과목: A, B" 목록이 있으면 그 목록을 후보로 쓴다 */
    var rel = [];
    var relRe = /([가-힣]{1,8})\s*관련 과목\s*:\s*([^\-]+?)(?=\s*-\s*[가-힣]{1,8}\s*관련 과목|\s*$)/g;
    var rm;
    while ((rm = relRe.exec(text))) rel = rel.concat(splitNames(rm[2]));
    rel = uniq(rel);

    /* ③ "… 중 N과목" */
    var mj = /중\s*(\d+)\s*과목/.exec(text);
    if (mj && !insideParen(text, mj.index)) {
      var n = Number(mj[1]);
      if (rel.length) return [listCond(n, rel, '제시 과목 관련 ' + n + '과목 이상', text, source)];
      var before = text.slice(0, mj.index);
      if (/포함/.test(before)) return [manualCond(text, source)];
      var seg = before;
      /* "국어, 영어, 수학, 과학, 한국사 기하, 미적분Ⅱ" 처럼 앞에 교과 목록이 붙은 경우 마지막 교과 뒤만 후보로 */
      seg = seg.replace(/(?:^|[\s,])(과학|수학|국어|영어|사회|한국사)\s+/g, '|');
      seg = seg.split('|').pop();
      seg = seg.split(/[\(（:]/).pop();
      var names = splitNames(seg);
      if (names.length >= 2 && names.length <= 12) {
        return [listCond(n, names, '제시 과목 중 ' + n + '과목 이상', text, source)];
      }
      var gm = GROUP_RE.exec(before);
      if (gm) {
        var scope = /진로\s*선택/.test(before) ? '진로선택' : /권장/.test(before) ? '권장' : '';
        return [groupCond(n, gm[1], scope, text, source)];
      }
      return [manualCond(text, source)];
    }

    /* ④ "N과목 이상" */
    var ma = /(\d+)\s*과목\s*이상/.exec(text);
    if (ma && !insideParen(text, ma.index)) {
      var n2 = Number(ma[1]);
      var pre = text.slice(0, ma.index).replace(/[\-–—·,:]\s*$/, '').trim();
      if (/포함/.test(pre)) return [manualCond(text, source)];
      if (rel.length) return [listCond(n2, rel, '제시 과목 관련 ' + n2 + '과목 이상', text, source)];

      var gm2 = GROUP_RE.exec(pre);
      var hasGroupCtx = gm2 && /(교과|진로\s*선택|진로선택|일반\s*선택|권장|과목|중)/.test(pre);
      if (hasGroupCtx) {
        var scope2 = /진로\s*선택/.test(pre) ? '진로선택' : /권장/.test(pre) ? '권장' : '';
        if (scope2 === '권장') {
          var recList = filterGroup(tokens.rec.concat(tokens.all), gm2[1]);
          if (recList.length >= 2) {
            return [listCond(n2, recList, gm2[1] + ' 권장과목 중 ' + n2 + '과목 이상', text, source)];
          }
        }
        return [groupCond(n2, gm2[1], scope2, text, source)];
      }

      /* 계열 목록: "물리학 및 화학 과목" */
      var famPre = pre.replace(/\s*과목$/, '').trim();
      var fams = ['물리학', '화학', '생명과학', '지구과학'].filter(function (f) { return famPre.indexOf(f) !== -1; });
      if (fams.length && /^(물리학|화학|생명과학|지구과학)(\s*(및|과|와|,)\s*(물리학|화학|생명과학|지구과학))*$/.test(famPre)) {
        return [familyCond(n2, fams, text, source)];
      }

      /* "제시 과목 중" / 맨 앞 숫자 — 제시 과목 전체를 후보로 */
      if (!pre || /제시 과목|이수|권장/.test(pre)) {
        if (tokens.all.length) return [listCond(n2, tokens.all, '제시 과목 중 ' + n2 + '과목 이상', text, source)];
      }
      return [manualCond(text, source)];
    }

    return [];
  }

  /* 단위(unit) 안의 "(… 중 N과목)" — 원문 core/recommended 문자열에서 뽑는다 */
  function parseParen(text, source) {
    var out = [];
    var re = /[\(（]([^()（）]{2,160})[\)）]/g;
    var m;
    while ((m = re.exec(String(text || '')))) {
      var inner = m[1];
      var mj = /중\s*(\d+)\s*과목/.exec(inner);
      var prefix = String(text || '').slice(0, m.index).trim();
      var gm = /(과학|수학|사회|국어|영어|제2외국어|한국사)\s*$/.exec(prefix);
      if (mj) {
        if (/포함/.test(inner)) { out.push(manualCond(m[0], source)); continue; }
        var names = splitNames(inner.slice(0, mj.index));
        if (names.length >= 2) {
          out.push(listCond(Number(mj[1]), names,
            (gm ? gm[1] + ' ' : '') + '제시 과목 중 ' + mj[1] + '과목 이상', m[0], source));
        } else if (gm) {
          out.push(groupCond(Number(mj[1]), gm[1], '', m[0], source));
        } else {
          out.push(manualCond(m[0], source));
        }
        continue;
      }
      var mg = /(\d+)\s*과목/.exec(inner);
      if (mg && gm) {
        out.push(groupCond(Number(mg[1]), gm[1], /진로\s*선택/.test(inner) ? '진로선택' : '', m[0], source));
      }
    }
    return out;
  }

  function parseUnit(unit) {
    if (!unit) return [];
    if (unit._conds) return unit._conds;
    var tokens = tokensObj(unit);
    var conds = [];
    conds = conds.concat(parseParen(unit.core, '핵심 조건'));
    conds = conds.concat(parseParen(unit.recommended, '권장 조건'));
    parseText(unit.core, tokens, '핵심 조건').forEach(function (c) { conds.push(c); });
    parseText(unit.recommended, tokens, '권장 조건').forEach(function (c) { conds.push(c); });
    parseText(unit.note, tokens, '비고').forEach(function (c) { conds.push(c); });

    /* 중복 제거 — 같은 조건이 core·note 에 반복되는 경우 */
    var seen = {}, out = [];
    conds.forEach(function (c) {
      var key = [c.kind, c.n, c.mode || '', c.group || '', c.scope || '',
        (c.list || c.families || []).map(function (x) { return M.keyOf(x); }).sort().join('|'),
        c.kind === 'manual' ? String(c.raw).slice(0, 40) : ''].join('§');
      if (seen[key]) return;
      seen[key] = 1;
      out.push(c);
    });
    unit._conds = out;
    return out;
  }

  /* ---------- 판정 ---------- */

  function poolOf(subjects) {
    return (subjects || []).map(function (s) {
      return { name: s.name, gua: s.gua || (s.x && s.x.gua) || '' };
    });
  }

  function schoolPool(school) {
    return poolOf(school && school.subjects);
  }

  function evalCond(cond, pool) {
    if (!cond || cond.kind !== 'count') {
      return { status: 'manual', have: null, need: cond ? cond.n : null, names: [], label: '개별 확인', cond: cond };
    }
    var need = cond.n;
    var names = [];
    if (cond.mode === 'group') {
      pool.forEach(function (s) {
        if (groupOf(s.name, s.gua) !== cond.group) return;
        if (COMMON_ONLY[M.keyOf(s.name)]) return;
        if (cond.scope === '진로선택' && !isJinro(s.name)) return;
        names.push(s.name);
      });
    } else if (cond.mode === 'list') {
      var keys = (cond.list || []).map(M.keyOf);
      pool.forEach(function (s) {
        if (keys.indexOf(M.keyOf(s.name)) !== -1) names.push(s.name);
      });
    } else if (cond.mode === 'family') {
      pool.forEach(function (s) {
        if ((cond.families || []).some(function (f) { return inFamily(s.name, f); })) names.push(s.name);
      });
    }
    names = uniq(names);
    var have = names.length;
    return {
      status: have >= need ? 'met' : 'short',
      have: have, need: need, names: names,
      lack: Math.max(0, need - have), cond: cond
    };
  }

  function judgeUnit(unit, pool) {
    return parseUnit(unit).map(function (c) { return evalCond(c, pool); });
  }

  function summary(results) {
    var s = { total: 0, met: 0, short: 0, manual: 0, credits: 0 };
    (results || []).forEach(function (r) {
      s.total++;
      if (r.status === 'met') s.met++;
      else if (r.status === 'short') s.short++;
      else if (r.cond && r.cond.kind === 'credits') s.credits++;
      else s.manual++;
    });
    return s;
  }

  /* 한 줄 표기: "2/3과목 · 1과목 부족" */
  function chipText(r) {
    if (!r || r.status === 'manual') {
      return r && r.cond && r.cond.kind === 'credits' ? '학점 기준 · 개별 확인' : '개별 확인';
    }
    if (r.status === 'met') return r.need + '/' + r.need + '과목 충족';
    return r.have + '/' + r.need + '과목 · ' + r.lack + '과목 부족';
  }

  global.Condition = {
    parseUnit: parseUnit,
    judgeUnit: judgeUnit,
    evalCond: evalCond,
    summary: summary,
    chipText: chipText,
    schoolPool: schoolPool,
    poolOf: poolOf,
    groupOf: groupOf,
    isJinro: isJinro
  };
})(window);
