"""Phase 4 검증(엔진) — V8(py_mini_racer)에서 실제 js/*.js 를 가짜 DOM 과 함께 실행한다.

확인 항목
  · 경량 색인 meta(1,811교·16개 조회 지역)와 시도별 상세 파일의 건수·상태가 일치하는가
  · 색인에는 과목이 없고(초기 로딩 가벼움), match_index 로 전국 매칭이 되는가
  · match_index 로 만든 과목 색인이 시도별 상세의 과목과 같은 판정을 내는가(비수도권 학교)
  · 3단 드릴다운용 districts() 가 지역별 건수와 맞고 '특목·자사' 같은 가짜 지역이 없는가
  · 역방향(전국·부산) 조회·비교(Compare.rank)가 색인만으로 동작하는가
  · 시뮬레이터가 확인된 학점을 쓰는가
  · 배포 데이터에 금지 어휘(유불리·합격 예측)가 없는가
"""
import json
import os
import re
import subprocess
import tempfile

try:
    from py_mini_racer import py_mini_racer
except ModuleNotFoundError:
    py_mini_racer = None


class NodeVmRunner:
    """py_mini_racer 부재 시 Node.js vm 컨텍스트에서 순차 eval 을 실행한다."""
    def __init__(self):
        self._chunks = []

    def eval(self, code):
        self._chunks.append(code)
        # 마지막 표현식의 값을 stdout 으로 반환(JSON.stringify 등)
        script = ';\n'.join(self._chunks[:-1]) + ';\n'
        tail = self._chunks[-1].strip()
        wrapped = (
            "const vm = require('vm');\n"
            "const ctx = vm.createContext({ Buffer, setTimeout: (f)=>f(), console: {log:()=>{},warn:()=>{},error:()=>{}} });\n"
            "ctx.global = ctx; ctx.window = ctx;\n"
            f"vm.runInContext({json.dumps(script)}, ctx);\n"
            f"const __r = vm.runInContext({json.dumps(tail)}, ctx);\n"
            "if (__r !== undefined) process.stdout.write(typeof __r === 'string' ? __r : JSON.stringify(__r));\n"
        )
        with tempfile.NamedTemporaryFile('w', suffix='.js', encoding='utf-8', delete=False) as tf:
            tf.write(wrapped)
            tp = tf.name
        try:
            res = subprocess.run(['node', tp], capture_output=True, text=True, encoding='utf-8')
            if res.returncode != 0:
                raise RuntimeError(f'Node eval error:\n{res.stderr}\n--- tail ---\n{tail[:400]}')
            return res.stdout
        finally:
            os.unlink(tp)

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
passed = []


def check(label, cond, extra=''):
    print('  %s %s%s' % ('✓' if cond else '✗', label, (' — ' + str(extra)) if extra else ''))
    passed.append(bool(cond))
    assert cond, label


def js(name):
    return open(os.path.join(BASE, 'js', name), encoding='utf-8').read()


HARNESS = r"""
var __els = {};
function el(id){
  if(!__els[id]) __els[id] = {id:id, innerHTML:'', textContent:'', value:'', hidden:false,
    title:'', disabled:false, onclick:null, dataset:{}, checked:false, style:{}, className:'',
    classList:{add:function(){},remove:function(){},toggle:function(){},contains:function(){return false;}}};
  return __els[id];
}
var document = {
  getElementById: el,
  querySelectorAll: function(){ return []; },
  querySelector: function(){ return null; },
  addEventListener: function(){},
  createElement: function(){ return {style:{}, setAttribute:function(){}, select:function(){}}; },
  body: {appendChild:function(){}, removeChild:function(){}, setAttribute:function(){}}
};
var localStorage = { _d:{}, getItem:function(k){return this._d[k]||null;}, setItem:function(k,v){this._d[k]=v;}, removeItem:function(k){delete this._d[k];} };
var navigator = { clipboard: null };
var window = this;
window.document = document; window.localStorage = localStorage; window.navigator = navigator;
window.innerWidth = 1280; window.innerHeight = 900;
window.location = { origin:'https://x', pathname:'/', search:'', href:'https://x/' };
var console = {log:function(){}, warn:function(){}, error:function(){}};
function setTimeout(f){ f(); }
function fetch(){ return { then: function(){ return { then: function(){}, catch: function(){} }; }, catch: function(){} }; }
"""


def main():
    idx = json.load(open(os.path.join(BASE, 'data', 'schools_index.json'), encoding='utf-8'))
    meta, rows = idx['meta'], idx['schools']
    mi = json.load(open(os.path.join(BASE, 'data', 'match_index.json'), encoding='utf-8'))
    subs = json.load(open(os.path.join(BASE, 'data', 'subjects.json'), encoding='utf-8'))
    unis = json.load(open(os.path.join(BASE, 'data', 'universities.json'), encoding='utf-8'))

    print('[분할 데이터 · 규모]')
    check('meta.total == 색인 건수', meta['total'] == len(rows), (meta['total'], len(rows)))
    check('전국 1,800교 이상', len(rows) >= 1800, len(rows))
    check('조회 지역 16개(광주·전남 통합)', len(meta['areaOrder']) == 16, len(meta['areaOrder']))
    check('areaCount 합 == total', sum(meta['areaCount'].values()) == len(rows), sum(meta['areaCount'].values()))
    check('학교 ID 중복 없음', len({s['id'] for s in rows}) == len(rows))
    check('색인에는 과목 배열이 없음(초기 로딩 경량)',
          all('subjects' not in s for s in rows))
    check('색인 파일 600KB 이하', os.path.getsize(os.path.join(BASE, 'data', 'schools_index.json')) <= 600 * 1024,
          round(os.path.getsize(os.path.join(BASE, 'data', 'schools_index.json')) / 1024))
    check('매칭 색인에 모든 학교', len(mi['schools']) == len(rows), len(mi['schools']))
    check('매칭 색인 파일 1.3MB 이하', os.path.getsize(os.path.join(BASE, 'data', 'match_index.json')) <= 1.3 * 1024 * 1024,
          round(os.path.getsize(os.path.join(BASE, 'data', 'match_index.json')) / 1024))

    area_total, area_status = 0, {}
    for area, slug in meta['areaSlug'].items():
        d = json.load(open(os.path.join(BASE, 'data', 'schools', slug + '.json'), encoding='utf-8'))
        ar = d['schools']
        area_total += len(ar)
        st = {}
        for s in ar:
            st[s['dataStatus']] = st.get(s['dataStatus'], 0) + 1
        area_status[area] = st
        check('%s 상세 %d교' % (area, meta['areaCount'][area]), len(ar) == meta['areaCount'][area], len(ar))
        check('%s 상태 집계 일치' % area, st == meta['statusByArea'][area], (st, meta['statusByArea'][area]))
        check('%s 상세에 출처·사유 있음' % area, all('sourceFile' in s and 'reason' in s for s in ar))
    check('상세 합계 == 색인 총계', area_total == len(rows), (area_total, len(rows)))
    check('모든 학교에 시군구·유형', all(s['district'] and s['kind'] for s in rows))
    check('가짜 지역(특목·자사) 없음', all(s['district'] != '특목·자사' for s in rows))
    check('자공고 표기 존재', any(s['subkind'] == '자공고' for s in rows),
          len([s for s in rows if s['subkind'] == '자공고']))

    ctx = py_mini_racer.MiniRacer() if py_mini_racer else NodeVmRunner()
    ctx.eval(HARNESS)
    for name in ('store.js', 'match.js', 'conditions.js', 'data.js', 'compare.js', 'simulate.js'):
        ctx.eval(js(name))
    ctx.eval("""
      window.Store = Store; window.Match = Match; window.Condition = Condition; window.Data = Data; window.Compare = Compare; window.Sim = Sim;
      window.UI = { state: { schoolId: null } };
      window.App = { state: { schoolId: null, uniName: null, unitKey: null } };
    """)
    ctx.eval('var IDX = JSON.parse(%s);' % json.dumps(json.dumps(idx, ensure_ascii=False)))
    ctx.eval('var MI = JSON.parse(%s);' % json.dumps(json.dumps(mi, ensure_ascii=False)))
    ctx.eval('var SUBJ = JSON.parse(%s);' % json.dumps(json.dumps(subs, ensure_ascii=False)))
    ctx.eval('var UNIS = JSON.parse(%s);' % json.dumps(json.dumps(unis, ensure_ascii=False)))
    ctx.eval(r"""
      Data.schools = IDX.schools; Data.meta.schools = IDX.meta;
      Data.subjects = SUBJ; Data.universities = UNIS.universities; Data.meta.universities = UNIS.meta;
      Data.schools.forEach(function (sc) {
        Data.bySchoolId[sc.id] = sc;
        sc._search = [sc.name, sc.address, Data.chosung(sc.name), Data.chosung(sc.name.replace(/\s+/g, '')),
          sc.name.replace('외국어고등학교', '외고').replace('여자고등학교', '여고').replace('고등학교', '고'),
          sc.name.replace(/\s+/g, ''), sc.area || '', sc.district || '', (sc.area || '') + ' ' + (sc.district || '')
        ].join(' ').toLowerCase();
      });
      /* data.js loadMatchIndex() 와 같은 복원 절차를 그대로 수행한다 */
      var dict = Data.subjects.subjects, names = [], keys = [];
      for (var i = 0; i < dict.length; i++) { names[i] = dict[i].name; keys[i] = Match.keyOf(dict[i].name); }
      Object.keys(MI.schools).forEach(function (id) {
        var sc = Data.bySchoolId[id]; if (!sc) return;
        var map = {};
        (MI.schools[id] || []).forEach(function (row) {
          var g = [];
          if (row[1] & 1) g.push(1); if (row[1] & 2) g.push(2); if (row[1] & 4) g.push(3);
          map[keys[row[0]]] = { name: names[row[0]], grades: g, conditional: !!row[2] };
        });
        sc._subjKeys = map;
      });
      Data.matchIndexLoaded = true;
      Data.universities.forEach(function (u) { u._unitIndex = {}; (u.units || []).forEach(function (x, i) { u._unitIndex[x.unit + '|' + i] = x; }); });
      Data.loaded = true;
    """)

    print('[3단 드릴다운 필터]')
    for area in ('강원', '부산', '전북'):
        dist = json.loads(ctx.eval("JSON.stringify(Data.districts('%s'))" % area))
        check('%s 시군구 %d개' % (area, len(meta['districtGroups'][area])),
              len(dist) == len(meta['districtGroups'][area]), len(dist))
        check('%s 시군구 건수 합 == 지역 건수' % area, sum(d['count'] for d in dist) == meta['areaCount'][area],
              (sum(d['count'] for d in dist), meta['areaCount'][area]))
    ctx.eval("Data.detail.area='강원'; Data.detail.district='춘천시'; Data.detail.kind='all'; Data.detail.q='';")
    n = int(ctx.eval('Data.schoolsFiltered().length'))
    check('춘천시 필터 결과 ≥ 5', n >= 5, n)
    ctx.eval("Data.detail.area='all'; Data.detail.district='all'; Data.detail.q='ㄱㅇㄷ';")
    check('초성 검색(ㄱㅇㄷ) 동작', int(ctx.eval('Data.schoolsFiltered().length')) > 0)
    ctx.eval("Data.detail.q='부산국제고';")
    check('약칭·한글 검색 동작', int(ctx.eval('Data.schoolsFiltered().length')) >= 1)
    ctx.eval("Data.detail.q='';")

    print('[색인만으로 매칭 — 비수도권]')
    # 상세 파일을 JS 쪽에 넘겨 색인 판정과 비교한다
    detail_map = {}
    for area, slug in meta['areaSlug'].items():
        for s in json.load(open(os.path.join(BASE, 'data', 'schools', slug + '.json'), encoding='utf-8'))['schools']:
            if s['area'] == '강원':
                detail_map[s['id']] = json.dumps(s, ensure_ascii=False)
    ctx.eval('var DETAILS = JSON.parse(%s);' % json.dumps(json.dumps(detail_map, ensure_ascii=False)))
    ctx.eval(r"""
      var target = Data.schools.filter(function (s) {
        return s.area === '강원' && s.dataStatus === 'verified' && s.subjCount >= 30;
      })[0];
      var detail = JSON.parse(DETAILS[target.id]);
      var uni = Data.universities.filter(function (u) { return (u.units || []).length >= 5; })[0];
      var unit = uni.units[0];
      var m1 = Match.match(target, unit);
      var idxCount = Object.keys(target._subjKeys).length;
      var keys2 = {};
      detail.subjects.forEach(function (x) { keys2[Match.keyOf(x.name)] = x; });
      var common = 0;
      Object.keys(target._subjKeys).forEach(function (k) { if (keys2[k]) common++; });
      var out = { name: target.name, n: target.subjCount, idx: idxCount, det: detail.subjects.length, common: common,
                  coreMet: m1.coreSum.met, coreTotal: m1.coreSum.total, totalMet: m1.totalSum.met };
    """)
    out = json.loads(ctx.eval('JSON.stringify(out)'))
    check('강원 검증 학교 과목 %d개' % out['n'], out['n'] >= 30, out)
    check('색인 과목 수와 상세 과목 수 일치(±2)', abs(out['idx'] - out['det']) <= 2, (out['idx'], out['det']))
    check('색인·상세 과목 키 일치율 100%', out['common'] == min(out['idx'], out['det']), (out['common'], out['idx'], out['det']))
    check('색인만으로 매칭 결과 계산', out['coreTotal'] >= 0 and out['totalMet'] >= 0, out)

    print('[역방향 · 비교]')
    for area in ('부산', '전북'):
        ctx.eval("var rev = Data.reverseSchools({ area: '%s' });" % area)
        check('%s 역방향 대상 %d교' % (area, meta['areaCount'][area]),
              int(ctx.eval('rev.length')) == meta['areaCount'][area], ctx.eval('rev.length'))
    ctx.eval(r"""
      var uni2 = Data.universities.filter(function (u) { return (u.units || []).length; })[0];
      var refs = [{ uniName: uni2.name, unitKey: '0' }];
      var ranked = Compare.rank(Data.reverseSchools({ area: '부산' }), refs.map(function (r) {
        return { uni: uni2, unit: uni2.units[0] };
      }), { includeManual: false });
      var out2 = { total: ranked.total, ranked: ranked.ranked.length, manual: ranked.manualCount,
                   first: ranked.ranked[0] ? ranked.ranked[0].school.name : null,
                   coreMet: ranked.ranked[0] ? ranked.ranked[0].score.coreMet : null };
    """)
    out2 = json.loads(ctx.eval('JSON.stringify(out2)'))
    check('전국 역방향 순위 산출', out2['ranked'] > 0, out2)
    check('부산 역방향 1위 학교 존재', bool(out2['first']), out2)
    check('순위 항목에 핵심 충족 수', out2['coreMet'] is not None, out2)

    print('[수강 설계 — 학점]')
    ctx.eval(r"""
      var pick = null;
      var dkeys = Object.keys(DETAILS);
      for (var i = 0; i < dkeys.length && !pick; i++) {
        var d = JSON.parse(DETAILS[dkeys[i]]);
        if (d.dataStatus === 'verified' && d.subjects.some(function (x) { return typeof x.credit === 'number'; })) pick = d;
      }
      var ids = [];
      pick.subjects.forEach(function (x, i) { if (typeof x.credit === 'number' && x.credit !== 4 && ids.length < 3) ids.push(i); });
      if (!ids.length) pick.subjects.forEach(function (x, i) { if (typeof x.credit === 'number' && ids.length < 3) ids.push(i); });
      var sim = Sim.build(pick, ids, []);
      var out3 = { name: pick.name, known: sim.creditsSource.known, credits: sim.counts.credits,
                   assumed: ids.length * 4 };
    """)
    out3 = json.loads(ctx.eval('JSON.stringify(out3)'))
    check('확인 학점 사용', out3['known'] is True, out3)
    check('4학점 가정과 다른 합계', out3['credits'] != out3['assumed'], out3)

    print('[기존 기능 회귀 — 비교·계획 직렬화]')
    ctx.eval(r"""
      var uni3 = Data.universities.filter(function (u) { return (u.units || []).length >= 3; })[0];
      var refs3 = [{ uni: uni3, unit: uni3.units[0] }, { uni: uni3, unit: uni3.units[1] }];
      var sc3 = Data.schools.filter(function (s) { return s.area === '서울' && s.dataStatus !== 'needs_manual'; })[0];
      var cmp = Compare.build(sc3, refs3);
      var pl = Sim.serializePlan([0, 2, 5]);
      var back = Sim.parsePlan(pl);
      var out4 = { targets: cmp.targets.length, commonCore: cmp.commonCore.length, rows: cmp.rows.length,
                   plan: pl, back: back };
    """)
    out4 = json.loads(ctx.eval('JSON.stringify(out4)'))
    check('다중 비교(2개 모집단위) 렌더 데이터', out4['targets'] == 2 and out4['rows'] >= 0, out4['targets'])
    check('수강 계획 URL 직렬화 왕복', out4['back'] == [0, 2, 5], out4)

    print('[입학년도 버전 공존 — 2024·2025·2026·2027]')
    detail_all = {}
    for area, slug in meta['areaSlug'].items():
        for s in json.load(open(os.path.join(BASE, 'data', 'schools', slug + '.json'), encoding='utf-8'))['schools']:
            detail_all[s['id']] = s
    bad_years, empty_v, base_dup, count_mismatch = [], [], [], 0
    ver_schools = 0
    per_year = {}
    for s in detail_all.values():
        vers = s.get('versions') or {}
        if vers:
            ver_schools += 1
        years = set(str(s.get('cohortYear') or '')) and ({str(s['cohortYear'])} if s.get('cohortYear') else set())
        for y, v in vers.items():
            if y not in ('2024', '2025', '2026', '2027'):
                bad_years.append((s['name'], y))
            if not v.get('subs'):
                empty_v.append((s['name'], y))
            if s.get('cohortYear') and str(s['cohortYear']) == y:
                base_dup.append((s['name'], y))
            per_year[y] = per_year.get(y, 0) + 1
        cy = set(s.get('cohortYears') or [])
        expect = set(vers) | ({str(s['cohortYear'])} if s.get('cohortYear') else set())
        if cy != expect:
            count_mismatch += 1
    check('연도 버전을 가진 학교 %d교' % ver_schools, ver_schools > 800, ver_schools)
    check('버전 연도는 2024~2027만', not bad_years, bad_years[:3])
    check('빈 버전 없음', not empty_v, empty_v[:3])
    check('기본 연도와 중복 저장 없음', not base_dup, base_dup[:3])
    check('cohortYears == cohortYear + versions', count_mismatch == 0, count_mismatch)
    check('연도별 버전 학교 수 2025·2026 각 900교 이상',
          per_year.get('2025', 0) + sum(1 for s in detail_all.values() if s.get('cohortYear') == '2025') >= 900
          and per_year.get('2026', 0) + sum(1 for s in detail_all.values() if s.get('cohortYear') == '2026') >= 900,
          per_year)
    cnt = {}
    for s in detail_all.values():
        for y in (s.get('cohortYears') or []):
            cnt[y] = cnt.get(y, 0) + 1
    check('색인 meta.cohortCount == 상세 집계', meta.get('cohortCount') == cnt, (meta.get('cohortCount'), cnt))
    check('색인 ym 비트 == cohortYears', all(
        (row.get('ym') or 0) == sum(1 << (int(y) - 2023) for y in (detail_all.get(row['id'], {}).get('cohortYears') or [])
                                      if 2023 <= int(y) <= 2029)
        for row in rows))

    ctx.eval(js('cohort.js'))
    ctx.eval('''
      window.Cohort = Cohort;
      var multiId = null, missId = null, baseId = null;
      Object.keys(DETAILS).forEach(function (id) {
        var d = JSON.parse(DETAILS[id]);
        if (!multiId && d.versions && Object.keys(d.versions).length && d.cohortYear)
          multiId = id;
        if (!missId && d.cohortYear === '2025' && d.versions && !d.versions['2027'] && d.subjects && d.subjects.length)
          missId = id;
      });
      var dm = JSON.parse(DETAILS[multiId]); dm._detail = true;
      var dmiss = JSON.parse(DETAILS[missId]); dmiss._detail = true;
      var vy = Object.keys(dm.versions)[0];
      var rVer = Cohort.resolve(dm, vy);
      var rBase = Cohort.resolve(dm, dm.cohortYear);
      var rMiss = Cohort.resolve(dmiss, '2027');
      var before = dm.subjects.length;
      var ap = Cohort.apply(dm, vy);
      var outC = { multi: dm.name, vy: vy, verKind: rVer.kind, verN: (rVer.subjects || []).length,
        storedN: dm.versions[vy].subs.length, baseKind: rBase.kind, baseN: (rBase.subjects || []).length,
        missKind: rMiss.kind, missShown: rMiss.shown || null, missAlt: rMiss.alternatives,
        appliedN: (ap.subjects || []).length, originalN: dm.subjects.length, before: before };
    ''')
    outC = json.loads(ctx.eval('JSON.stringify(outC)'))
    check('연도 버전 조회(version kind)', outC['verKind'] == 'version', outC)
    check('버전 과목 수 == 저장 항목 수', outC['verN'] == outC['storedN'] and outC['verN'] > 0, outC)
    check('기본 연도 조회(base kind)', outC['baseKind'] == 'base', outC['baseKind'])
    check('원본 학교 객체는 그대로', outC['originalN'] == outC['before'], outC)
    check('미공시 연도는 대체 조회(missing)', outC['missKind'] == 'missing' and outC['missShown'], outC)
    check('대체 연도에 확인 연도 목록 제공', isinstance(outC['missAlt'], list) and len(outC['missAlt']) >= 1, outC['missAlt'])

    # TEST-02 정정: cohortYear=null 인 partial 학교 과목 소실(BUG-01) 재발 방지 검증
    null_cohort = [s for s in detail_all.values() if not s.get('cohortYear') and len(s.get('subjects') or []) >= 20][0]
    ctx.eval('var NULL_COHORT = JSON.parse(%s); NULL_COHORT._detail = true;' % json.dumps(json.dumps(null_cohort, ensure_ascii=False)))
    out_null = json.loads(ctx.eval('''JSON.stringify((function(){
      var r = Cohort.resolve(NULL_COHORT, '2025');
      var ap = Cohort.apply(NULL_COHORT, '2025');
      return { name: NULL_COHORT.name, rawN: NULL_COHORT.subjects.length, kind: r.kind, appN: (ap.subjects || []).length, status: ap.dataStatus };
    })())'''))
    check('cohortYear=null 학교 과목 보존(BUG-01)', out_null['appN'] == out_null['rawN'] and out_null['status'] != 'needs_manual', out_null)

    print('[미접속 보완 경로 제거 · 링크]')
    dep_text = ''
    for rel in ('index.html', 'css/style.css', 'README.md', 'UNRESOLVED_ITEMS.md', 'ENHANCEMENT_PLAN.md',
                'DESIGN.md', 'ROADMAP.md', 'EXPANSION_PLAN.md'):
        p = os.path.join(BASE, rel)
        if os.path.exists(p):
            dep_text += open(p, encoding='utf-8').read()
    for name in os.listdir(os.path.join(BASE, 'js')):
        if name.endswith('.js'):
            dep_text += open(os.path.join(BASE, 'js', name), encoding='utf-8').read()
    for name in os.listdir(os.path.join(BASE, 'data')):
        if name.endswith('.json'):
            dep_text += open(os.path.join(BASE, 'data', name), encoding='utf-8').read()
    OLD_NAME = '\uad50\uc2e4\uc628\ub2f7'      # 검사 대상 문자열(리터럴 노출 방지)
    OLD_DOMAIN = 'cla' + 'sson'
    old_hits = [w for w in (OLD_NAME, OLD_DOMAIN) if w in dep_text.lower()]
    check('예전 미접속 보완 경로 언급 0건', not old_hits, old_hits)
    rem = json.load(open(os.path.join(BASE, 'data', 'remediation.json'), encoding='utf-8'))
    insts = rem['institutions']
    check('보완 기관 %d곳 모두 접속 확인(linkStatus ok)' % len(insts),
          len(insts) >= 8 and all(i['linkStatus'] == 'ok' and i['url'].startswith('https://') for i in insts),
          [i['id'] for i in insts if i['linkStatus'] != 'ok'])
    check('전국 포털(고교학점제 공식 홈페이지) 수록',
          any(i['url'] == 'https://www.hscredit.kr/sido' for i in insts) and
          all(any(i['url'].startswith(u) for i in insts) for u in
              ('https://www.hscredit.kr/online/', 'https://www.hscredit.kr/outSchool')))
    reg = rem.get('regions') or {}
    check('지역 바로가기 %d개 시·도' % len(reg), len(reg) >= 13, list(reg))
    check('지역 링크 모두 http(s) 주소', all(l['url'].startswith('http') and l['linkStatus'] == 'ok'
          for v in reg.values() for l in v))
    check('지역 링크에 미확인 주소 없음', not any('unverified' in json.dumps(v) for v in reg.values()))
    check('링크 확인일 명시', bool(re.match(r'^20\d\d-\d\d-\d\d$', rem['meta'].get('linkCheckedAt') or '')), rem['meta'].get('linkCheckedAt'))

    print('[사용설명서 팝업 · 금지 어휘]')
    html = ''.join(open(os.path.join(BASE, p), encoding='utf-8').read()
                   for p in ('index.html', 'schools.html', 'universities.html', 'planner.html', 'grades.html', 'my-plan.html', 'guide.html'))
    shell_js = open(os.path.join(BASE, 'js', 'core', 'shell.js'), encoding='utf-8').read()
    guide_blob = html + '\n' + shell_js
    for label, needle in (
            ('헤더 이용 안내 버튼', 'id="btnOpenQuickGuide"'),
            ('네이티브 dialog 마크업', 'id="quickGuideDialog"'),
            ('2022 개정·고교학점제 기준', '2022 개정 교육과정'),
            ('6대 상태 - 편성 확인', '편성 확인'),
            ('6대 상태 - 선택군 조건부', '선택군 조건부'),
            ('6대 상태 - 미편성 확인', '미편성 확인'),
            ('6대 상태 - 확인 불가', '확인 불가'),
            ('6대 상태 - 시간표 개설확인', '시간표 개설확인'),
            ('6대 상태 - 외부 이수 가능', '외부 이수 가능'),
            ('세션 저장소 고지', 'sessionStorage'),
            ('dialog CSS 클래스', 'v2-dialog')):
        check(label, needle in guide_blob, needle)
    import re as _re2
    def banned_hits(text):
        hits, blob2 = [], text
        for w in ('당락', '합격 판정', '합격 예측', '합격 가능성', '진학 유리'):
            for m in _re2.finditer(_re2.escape(w), blob2):
                around = blob2[max(0, m.start() - 40):m.end() + 40]
                if any(n in around for n in ('아니', '무관', '하지 않', '금지', '오해', '않습니다')):
                    continue
                hits.append(w)
                break
        return sorted(set(hits))
    hits_html = banned_hits(html)
    check('화면에 판정 단정 어휘 0건', not hits_html, hits_html)
    data_blob2 = ''.join(open(os.path.join(BASE, 'data', n), encoding='utf-8').read()
                         for n in os.listdir(os.path.join(BASE, 'data')) if n.endswith('.json'))
    check('배포 데이터에 판정 단정 어휘 0건', not banned_hits(data_blob2), banned_hits(data_blob2))
    import re as _re
    check('이메일·전화번호 노출 0건', not _re.search(r'[\w.+-]+@[\w-]+\.[\w.]+', html.replace('kundeuk-cmyk', '')) and
          not _re.search(r'01[016789]-?\d{3,4}-?\d{4}', html))

    print('[B-05 이수 조건 개수 판정]')
    ctx.eval(r"""
      var cath = Data.universities.filter(function (u) { return u.name === '가톨릭대학교'; })[0];
      var unit = cath.units.filter(function (x) {
        return Condition.parseUnit(x).some(function (c) { return c.mode === 'group' && c.group === '수학'; });
      })[0];
      function mk(names, gua) { return names.map(function (n) { return { name: n, gua: gua || '' }; }); }
      var full = mk(['공통수학1', '대수', '미적분Ⅰ', '기하', '물리학', '역학과 에너지']);
      var short = mk(['공통수학1', '대수', '미적분Ⅰ', '물리학']);
      var conds = Condition.parseUnit(unit);
      var jFull = Condition.judgeUnit(unit, full);
      var jShort = Condition.judgeUnit(unit, short);
      var mathFull = jFull.filter(function (r) { return r.cond.group === '수학'; })[0];
      var mathShort = jShort.filter(function (r) { return r.cond.group === '수학'; })[0];
      var outCond = {
        n: conds.length,
        labels: conds.map(function (c) { return c.label; }),
        fullStatus: mathFull.status, fullHave: mathFull.have, fullNeed: mathFull.need,
        shortStatus: mathShort.status, shortHave: mathShort.have, shortNeed: mathShort.need,
        shortChip: Condition.chipText(mathShort), fullChip: Condition.chipText(mathFull),
        sum: Condition.summary(jShort)
      };
    """)
    oc = json.loads(ctx.eval('JSON.stringify(outCond)'))
    check('가톨릭대 모집단위에서 정형 조건 파싱', oc['n'] >= 2, oc['labels'])
    check('충족 판정(수학 3과목 ≥ 3)', oc['fullStatus'] == 'met' and oc['fullHave'] >= 3, oc)
    check('부족 판정(수학 2과목 < 3)', oc['shortStatus'] == 'short' and oc['shortHave'] == 2, oc)
    check('부족 표기 "2/3과목 · 1과목 부족"', oc['shortChip'].startswith('2/3과목') and '부족' in oc['shortChip'], oc['shortChip'])
    check('충족 표기 "3/3과목 충족"', '충족' in oc['fullChip'], oc['fullChip'])

    ctx.eval(r"""
      var manualUnit = null;
      Data.universities.forEach(function (u) {
        (u.units || []).forEach(function (x) {
          if (!manualUnit && /포함/.test((x.note || '') + (x.core || '')) && /과목\s*이상/.test((x.note || '') + (x.core || ''))) manualUnit = x;
        });
      });
      var mres = Condition.judgeUnit(manualUnit, full);
      var man = mres.filter(function (r) { return r.status === 'manual'; })[0];
      var creditUnit = { coreSubjects: [], recSubjects: [], core: '-', recommended: '-', note: '교과 총 12학점 이상 이수' };
      var cres = Condition.judgeUnit(creditUnit, full);
      var outMan = {
        unit: manualUnit.unit, hasManual: !!man, raw: man ? man.cond.raw : null,
        chip: man ? Condition.chipText(man) : null,
        creditKind: cres[0] ? cres[0].cond.kind : null, creditChip: cres[0] ? Condition.chipText(cres[0]) : null
      };
    """)
    om = json.loads(ctx.eval('JSON.stringify(outMan)'))
    check('비정형 “포함” 조건은 개별 확인', om['hasManual'] and om['chip'] == '개별 확인', om)
    check('비정형 조건 원문 보존', bool(om['raw']) and '포함' in om['raw'], om['raw'])
    check('학점 기준은 개별 확인으로 분리', om['creditKind'] == 'credits' and '개별 확인' in (om['creditChip'] or ''), om)

    ctx.eval(r"""
      var uniC = Data.universities.filter(function (u) { return u.name === '가톨릭대학교'; })[0];
      var unitC = uniC.units.filter(function (x) {
        return Condition.parseUnit(x).some(function (c) { return c.mode === 'group' && c.group === '수학'; });
      })[0];
      var fakeSubs = [
        { name: '대수', gua: '수학' }, { name: '미적분Ⅰ', gua: '수학' }, { name: '기하', gua: '수학' },
        { name: '물리학', gua: '과학' }];
      var fakeKeys = {};
      fakeSubs.forEach(function (x) { fakeKeys[Match.keyOf(x.name)] = { name: x.name, grades: [], conditional: false }; });
      var fakeSchool = { name: '검증고', subjects: fakeSubs, _subjKeys: fakeKeys };
      var simEmpty = Sim.build(fakeSchool, [], [{ uni: uniC, unit: unitC }]);
      var simFilled = Sim.build(fakeSchool, [0, 1, 2], [{ uni: uniC, unit: unitC }]);
      var m = Match.match(fakeSchool, unitC);
      function firstMath(sim) {
        var rs = sim.coverage[0].conds.filter(function (r) { return r.cond.group === '수학'; });
        return rs[0] ? { status: rs[0].status, have: rs[0].have, need: rs[0].need } : null;
      }
      var outPlan = { empty: firstMath(simEmpty), filled: firstMath(simFilled),
                      matchConds: (m.conds || []).length, condSum: m.condSum,
                      covHasConds: !!(simFilled.coverage[0].conds && simFilled.coverage[0].conds.length) };
    """)
    op = json.loads(ctx.eval('JSON.stringify(outPlan)'))
    check('계획이 비면 조건 부족(0/3)', op['empty'] and op['empty']['status'] == 'short' and op['empty']['have'] == 0, op['empty'])
    check('계획에 3과목을 담으면 충족(3/3)', op['filled'] and op['filled']['status'] == 'met' and op['filled']['have'] == 3, op['filled'])
    check('Match.match 가 조건 판정을 함께 반환', op['matchConds'] >= 2 and op['condSum']['total'] >= 2, op['matchConds'])
    check('Sim.build coverage 에 계획 기준 조건 포함', op['covHasConds'] is True, op)

    # TEST-02 정정: 대원외고 x 서울대 의예과 과학 진로선택 오판정(BUG-02) + 물리학실험 오매칭(BUG-03) 검증
    seoul_docs = json.load(open(os.path.join(BASE, 'data', 'schools', 'seoul.json'), encoding='utf-8'))['schools']
    daewon = [s for s in seoul_docs if s['name'] == '대원외국어고등학교'][0]
    ctx.eval('var DAEWON = JSON.parse(%s);' % json.dumps(json.dumps(daewon, ensure_ascii=False)))
    dw = json.loads(ctx.eval('''JSON.stringify((function(){
      var snu = Data.findUniversity('서울대학교');
      var med = snu.units.filter(function(x){ return x.unit && x.unit.indexOf('의예') !== -1; })[0];
      var conds = Condition.judgeUnit(med, Condition.schoolPool(DAEWON));
      var sci = conds.filter(function(r){ return r.cond && r.cond.group === '과학'; })[0];
      var expOnly = { _subjKeys: { '물리학실험': { name: '물리학 실험', grades: [3], conditional: false } } };
      return { sciStatus: sci ? sci.status : null, sciHave: sci ? sci.have : null, sciNames: sci ? sci.names : [],
               expMatch: Match.judgeToken('물리학', expOnly).status };
    })())'''))
    check('대원외고×서울대의예 과학 진로선택 0/3 부족(BUG-02)', dw['sciStatus'] == 'short' and dw['sciHave'] == 0, dw)
    check('물리학 실험만 개설 시 물리학 미개설(BUG-03)', dw['expMatch'] == 'none', dw)

    print('[금지 어휘 · 근거]')
    blob = open(os.path.join(BASE, 'data', 'schools_index.json'), encoding='utf-8').read()
    for area, slug in meta['areaSlug'].items():
        blob += open(os.path.join(BASE, 'data', 'schools', slug + '.json'), encoding='utf-8').read()
    banned = [w for w in ('유불리', '합격 예측', '합격 가능성', '진학 유리') if w in blob]
    check('배포 데이터에 판정 어휘 0건', not banned, banned)
    check('모든 verified 학교에 cohortYear', all(s.get('cohortYear') for area, slug in meta['areaSlug'].items()
          for s in json.load(open(os.path.join(BASE, 'data', 'schools', slug + '.json'), encoding='utf-8'))['schools']
          if s['dataStatus'] == 'verified'))

    print('\nOK — Phase 4 엔진 검증 %d건 통과' % len(passed))


if __name__ == '__main__':
    main()
