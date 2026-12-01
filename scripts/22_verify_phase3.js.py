"""Phase 3 이력 검증 — Phase 4에서 data/schools.json 을 data/schools_index.json + data/schools/{sido}.json 으로 나누어 이 스크립트는 과거 기록으로만 남긴다(실행 대상 아님). 최신 검증은 28_verify_phase4.js.py.

Phase 3 검증(엔진) — V8(py_mini_racer)에서 실제 js/*.js 를 가짜 DOM 과 함께 실행한다.

확인 항목
  · data/schools.json 이 수도권 750개교(서울·인천·경기)와 일치하고 지역 키가 meta.districtGroups 와 맞는가
  · 과목 학기(terms)·학점(credit)·택1 그룹(group) 값이 형식에 맞는가
  · Data.districts 정렬(특목·자사 → 서울 → 인천 → 경기)과 초성 검색 색인
  · 시뮬레이터가 확인된 학점을 쓰고, 없으면 4학점 가정으로 되돌아가는가
  · 택1 그룹이 있는 학교에서 같은 그룹 2과목 선택 시 경고가 나오는가
"""
import json
import os
import re

from py_mini_racer import py_mini_racer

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
    schools = json.load(open(os.path.join(BASE, 'data', 'schools.json'), encoding='utf-8'))
    unis = json.load(open(os.path.join(BASE, 'data', 'universities.json'), encoding='utf-8'))
    subjects = json.load(open(os.path.join(BASE, 'data', 'subjects.json'), encoding='utf-8'))
    meta = schools['meta']
    rows = schools['schools']

    ctx = py_mini_racer.MiniRacer()
    ctx.eval(HARNESS)
    for name in ('store.js', 'match.js', 'data.js', 'simulate.js'):
        ctx.eval(js(name))
    ctx.eval("""
      window.Store = Store; window.Match = Match; window.Data = Data; window.Sim = Sim;
      window.UI = { state: { schoolId: null } };
      window.App = { state: { schoolId: null, uniName: null, unitKey: null } };
    """)
    ctx.eval('var SCHOOLS = JSON.parse(%s);' % json.dumps(json.dumps(schools, ensure_ascii=False)))
    ctx.eval('var UNIS = JSON.parse(%s);' % json.dumps(json.dumps(unis, ensure_ascii=False)))
    ctx.eval('var SUBJ = JSON.parse(%s);' % json.dumps(json.dumps(subjects, ensure_ascii=False)))
    ctx.eval("""
      Data.schools = SCHOOLS.schools; Data.meta.schools = SCHOOLS.meta;
      Data.universities = UNIS.universities; Data.meta.universities = UNIS.meta;
      Data.subjects = SUBJ;
      Data.schools.forEach(function (sc) {
        Data.bySchoolId[sc.id] = sc;
        sc._search = [sc.name, sc.address, Data.chosung(sc.name), sc.name.replace('고등학교','고')].join(' ').toLowerCase();
        sc._subjKeys = {};
        (sc.subjects || []).forEach(function (x) { sc._subjKeys[Match.keyOf(x.name)] = x; });
      });
      Data.universities.forEach(function (u) { u._unitIndex = {}; (u.units || []).forEach(function (x, i) { u._unitIndex[x.unit + '|' + i] = x; }); });
      Data.loaded = true;
    """)

    print('[데이터 규모]')
    check('meta.total == 실제 목록', meta['total'] == len(rows), (meta['total'], len(rows)))
    check('수도권 750개교', len(rows) == 750, len(rows))
    areas = {a: sum(1 for s in rows if s['area'] == a) for a in ('서울', '인천', '경기')}
    check('시·도 분포 서울 240 · 인천 96 · 경기 414', areas == {'서울': 240, '인천': 96, '경기': 414}, areas)
    check('meta.areaCount 일치', meta['areaCount'] == areas, meta['areaCount'])
    check('학교 ID 중복 없음', len({s['id'] for s in rows}) == len(rows))
    check('모든 학교에 지역·유형', all(s['district'] and s['kind'] for s in rows))
    groups = meta['districtGroups']
    check('지역 필터 목록 서울 25', len(groups['서울']) == 25, len(groups['서울']))
    check('지역 필터 목록 인천 10 이상', len(groups['인천']) >= 10, len(groups['인천']))
    check('지역 필터 목록 경기 31', len(groups['경기']) == 31, len(groups['경기']))
    check('학교 지역 키가 meta.districtGroups 안에 있음',
          all((s['district'] == '특목·자사') or (s['district'] in groups[s['area']]) for s in rows))
    st = {}
    for s in rows:
        st[s['dataStatus']] = st.get(s['dataStatus'], 0) + 1
    check('상태 분포 meta 일치', st == meta['statusCount'], (st, meta['statusCount']))

    print('[과목 데이터]')
    terms_re = re.compile(r'^[1-3]-[12]$')
    bad_terms = [s['name'] for s in rows for x in s['subjects'] for t in x['terms'] if not terms_re.match(t)]
    check('학기 표기 1-1~3-2 형식', not bad_terms, bad_terms[:3])
    bad_credit = [x['name'] for s in rows for x in s['subjects'] if 'credit' in x and not (isinstance(x['credit'], (int, float)) and 0 < x['credit'] <= 12)]
    check('학점 값 범위(0~12)', not bad_credit, bad_credit[:3])
    with_credit = sum(1 for s in rows for x in s['subjects'] if 'credit' in x)
    with_group = sum(1 for s in rows for x in s['subjects'] if 'group' in x)
    check('학점을 읽은 학교가 100개교 이상 과목', with_credit > 5000, with_credit)
    check('택1 그룹을 읽은 과목 존재', with_group > 0, with_group)
    check('meta 집계와 일치(학점)', meta['subjectsWithCredit'] == with_credit, (meta['subjectsWithCredit'], with_credit))
    check('모든 과목에 교과군', all(x['gua'] for s in rows for x in s['subjects']))

    print('[지역 필터·초성 검색]')
    dist = json.loads(ctx.eval("JSON.stringify(Data.districts('all'))"))
    check('전체 지역 필터 정렬: 특목·자사 먼저', dist[0]['key'] == '특목·자사', dist[0]['key'])
    keys = [d['key'] for d in dist]
    check('전체 지역 필터에 인천·경기 시·군 포함', '연수구' in keys and '수원시' in keys, keys[:6])
    incheon = json.loads(ctx.eval("JSON.stringify(Data.districts('인천'))"))
    check('인천 지역 필터 개수 12(특목·자사 + 군·구 11)', len(incheon) == 12, len(incheon))
    check('인천 지역 필터에 특목·자사 포함', incheon[0]['key'] == '특목·자사')
    check('인천 시·군·구 필터 11개', len(meta['districtGroups']['인천']) == 11,
          len(meta['districtGroups']['인천']))
    ctx.eval("Data.detail.area = '경기'; Data.detail.district = '수원시'; Data.detail.kind='all'; Data.detail.q='';")
    n_suwon = int(ctx.eval("Data.schoolsFiltered().length"))
    check('경기 수원시 필터 결과 20개 이상', n_suwon >= 20, n_suwon)
    ctx.eval("Data.detail.area = 'all'; Data.detail.district = 'all'; Data.detail.q = 'ㅅㅇ';")
    n_cho = int(ctx.eval("Data.schoolsFiltered().length"))
    check('초성 검색 ㅅㅇ 결과 있음', n_cho > 0, n_cho)
    ctx.eval("Data.detail.q = '수원'")
    n_kr = int(ctx.eval("Data.schoolsFiltered().length"))
    check('한글 검색 수원 결과 있음', n_kr > 0, n_kr)
    ctx.eval("Data.detail.q = ''")

    print('[시뮬레이터 — 학점·택1 그룹]')
    ctx.eval("""
      var known = Data.schools.filter(function (s) {
        return s.dataStatus === 'verified' && (s.subjects || []).some(function (x) { return typeof x.credit === 'number'; });
      })[0];
      var ids = [];
      (known.subjects || []).forEach(function (x, i) {
        if (typeof x.credit === 'number' && x.credit !== 4 && ids.length < 3) ids.push(i);
      });
      if (!ids.length) (known.subjects || []).forEach(function (x, i) {
        if (typeof x.credit === 'number' && ids.length < 3) ids.push(i);
      });
      var sim = Sim.build(known, ids, []);
      var out1 = { name: known.name, creditsSource: sim.creditsSource, credits: sim.counts.credits,
                   assumed: ids.length * 4 };
      var plain = Data.schools.filter(function (s) {
        return (s.subjects || []).length > 5 && !(s.subjects || []).some(function (x) { return typeof x.credit === 'number'; });
      })[0];
      var sim2 = Sim.build(plain, [0, 1, 2], []);
      var out2 = { name: plain.name, creditsSource: sim2.creditsSource, credits: sim2.counts.credits };
    """)
    out1 = json.loads(ctx.eval('JSON.stringify(out1)'))
    out2 = json.loads(ctx.eval('JSON.stringify(out2)'))
    check('학점 확인 학교는 확인 학점을 사용', out1['creditsSource']['known'] is True, out1['creditsSource'])
    check('학점 확인 학교의 합계가 4학점 가정과 다름', out1['credits'] != out1['assumed'], (out1['credits'], out1['assumed']))
    check('학점 미확인 학교는 4학점 가정으로 계산',
          out2['creditsSource']['known'] is False and out2['credits'] == 12, out2['creditsSource'])

    ctx.eval("""
      var target = null;
      for (var i = 0; i < Data.schools.length && !target; i++) {
        var sc = Data.schools[i], cnt = {};
        (sc.subjects || []).forEach(function (x) { if (x.group) cnt[x.group] = (cnt[x.group] || 0) + 1; });
        for (var g in cnt) { if (cnt[g] >= 2) { target = { school: sc, group: g }; break; } }
      }
      var ids3 = [];
      (target.school.subjects || []).forEach(function (x, i) {
        if (x.group === target.group && ids3.length < 2) ids3.push(i);
      });
      var sim3 = Sim.build(target.school, ids3, []);
      var out3 = { name: target.school.name, group: target.group, ids: ids3,
                   warn: sim3.warnings.dup.length,
                   grouped: sim3.warnings.dup.filter(function (d) { return !!d.group; }).length };
    """)
    out3 = json.loads(ctx.eval('JSON.stringify(out3)'))
    check('택1 그룹 과목 2개 선택 시 중복 경고', out3['warn'] >= 1 and out3['grouped'] >= 1, out3)

    print('[역방향 — 수도권 전체]')
    ctx.eval("""
      var uni = Data.universities.filter(function (u) { return (u.units || []).length; })[0];
      var unit = uni.units[0];
      var rev = Data.reverseSchools({ area: '인천' });
      var out4 = { uni: uni.name, total: rev.length,
                   districts: Object.keys(rev.reduce(function (m, s) { m[s.district] = 1; return m; }, {})).length };
    """)
    out4 = json.loads(ctx.eval('JSON.stringify(out4)'))
    check('역방향 인천 지역 90개교 이상', out4['total'] >= 90, out4['total'])
    check('역방향 인천 군·구 10개 이상', out4['districts'] >= 10, out4['districts'])

    print('\nOK — Phase 3 엔진 검증 %d건 통과' % len(passed))


if __name__ == '__main__':
    main()
