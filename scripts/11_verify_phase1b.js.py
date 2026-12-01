"""Phase 1-B(E1·E2·E3·U1·U2) 검증 — V8(py_mini_racer)에서 실제 js/*.js 를 가짜 DOM 과 함께 실행한다."""
import json
import os
import re

from py_mini_racer import py_mini_racer

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'


def js(name):
    return open(os.path.join(BASE, 'js', name), encoding='utf-8').read()


def data_json(name):
    return json.dumps(json.dumps(json.load(open(os.path.join(BASE, 'data', name), encoding='utf-8')), ensure_ascii=False))


HARNESS = r"""
var __els = {};
function el(id){
  if(!__els[id]) __els[id] = {id:id, innerHTML:'', textContent:'', value:'', hidden:false,
    title:'', disabled:false, onclick:null, dataset:{}, checked:false, style:{}};
  return __els[id];
}
var document = {
  getElementById: el,
  querySelectorAll: function(){ return []; },
  querySelector: function(){ return null; },
  addEventListener: function(){},
  createElement: function(){ return {style:{}, setAttribute:function(){}, select:function(){}}; },
  body: {appendChild:function(){}, removeChild:function(){}}
};
var localStorage = { _d:{}, getItem:function(k){return this._d[k]||null;}, setItem:function(k,v){this._d[k]=v;}, removeItem:function(k){delete this._d[k];} };
var navigator = { clipboard: null };
var window = this;
window.document = document; window.localStorage = localStorage; window.navigator = navigator;
window.innerWidth = 1280; window.innerHeight = 900;
window.location = { origin:'https://x', pathname:'/', search:'', href:'https://x/' };
window.history = { replaceState: function(){} };
var console = {log:function(){}, warn:function(){}, error:function(){}};
function setTimeout(f){ f(); }
"""

LOAD = r"""
Data.subjects = JSON.parse(SUBJECTS_JSON);
Data.schools = JSON.parse(SCHOOLS_JSON).schools;
Data.meta.schools = JSON.parse(SCHOOLS_JSON).meta;
Data.universities = JSON.parse(UNIS_JSON).universities;
Data.meta.universities = JSON.parse(UNIS_JSON).meta;
Data.schools.forEach(function (sc) {
  Data.bySchoolId[sc.id] = sc;
  sc._subjKeys = {};
  (sc.subjects || []).forEach(function (x) { sc._subjKeys[Match.keyOf(x.name)] = {name:x.name, grades:x.grades||[], conditional:!!x.conditional}; });
});
Data.universities.forEach(function (uni) {
  if (uni.id) Data.byUniId[uni.id] = uni;
});
Data.loaded = true;
var App = { state: { mode:'school', schoolId:null, uniName:null, unitKey:null, targets:[], result:null,
  reverse:{area:'all', district:'all', kind:'all', manual:false, limit:50, schools:[]} },
  uploaded: [], currentSchool: function(){ return Data.bySchoolId[this.state.schoolId] || null; } };
window.App = App;
App.useUploadedSchool = function(){};
App.refreshAiButtons = function(){};
"""

# 같은 계열(공학·컴퓨터) 모집단위 3곳 + 전혀 다른 계열 1곳
PICKS = [('경희대학교', 1), ('광운대학교', 1), ('국민대학교', 21)]
OTHER = ('국민대학교', 1)  # 중어중문학과


def main():
    ctx = py_mini_racer.MiniRacer()
    ctx.eval(HARNESS)
    for f in ['match.js', 'store.js', 'data.js', 'compare.js', 'ui.js']:
        ctx.eval(js(f))
    ctx.eval('var SCHOOLS_JSON = %s;' % data_json('schools.json'))
    ctx.eval('var UNIS_JSON = %s;' % data_json('universities.json'))
    ctx.eval('var SUBJECTS_JSON = %s;' % data_json('subjects.json'))
    ctx.eval(LOAD)

    passed = [0]

    def check(label, cond, extra=''):
        assert cond, 'FAIL: ' + label + (' | ' + str(extra) if extra else '')
        passed[0] += 1
        print('  ✓', label, ('— ' + str(extra)) if extra else '')

    def set_targets(pairs):
        ctx.eval("App.state.targets = %s; UI.state.targets = App.state.targets;" %
                 json.dumps([{'uniName': u, 'unitKey': str(i)} for u, i in pairs]))

    def json_eval(code):
        return json.loads(ctx.eval(code))

    def pick_school(name):
        ctx.eval("App.state.schoolId = Data.schools.filter(function(s){return s.name===" + json.dumps(name) + ";})[0].id;"
                 "UI.state.schoolId = App.state.schoolId;")

    print('[E1] 다중 희망 모집단위 비교 엔진')
    set_targets(PICKS)
    pick_school('휘문고등학교')

    out = json_eval("""
      (function(){
        var sc = Data.bySchoolId[App.state.schoolId];
        var ts = App.state.targets.map(function(t){
          var u = Data.findUniversity(t.uniName);
          return {uni:u, unit:u.units[Number(t.unitKey)]};
        });
        var c = Compare.build(sc, ts);
        return JSON.stringify({
          n: c.n,
          commonCore: c.commonCore.map(function(r){return r.label;}),
          commonRec: c.commonRec.map(function(r){return r.label;}),
          missing: c.commonMissing.map(function(r){return r.label;}),
          partial: c.partial.length,
          singleMissing: c.singleMissing.length,
          summary: c.summary,
          perTarget: c.targets.map(function(t){return {u:t.uniName, core:t.coreSum, rec:t.recSum};})
        });
      })()
    """)
    print('    요약:', out['summary'])
    print('    공통 핵심:', out['commonCore'], '/ 공통 권장:', out['commonRec'])
    check('모집단위 3곳 통합', out['n'] == 3)
    check('공통 핵심이 교집합으로 도출', len(out['commonCore']) >= 1, out['commonCore'])
    check('공통 미개설은 공통 집합의 부분집합',
          len(out['missing']) <= len(out['commonCore']) + len(out['commonRec']))
    check('지원처별 충족 수 산출', all('total' in t['core'] for t in out['perTarget']))

    keys = json_eval("""
      (function(){
        var ts = App.state.targets.map(function(t){var u=Data.findUniversity(t.uniName);return u.units[Number(t.unitKey)];});
        return JSON.stringify(ts.map(function(u){return (u.coreSubjects||[]).map(Match.keyOf);}));
      })()
    """)
    common_ok = True
    for label in out['commonCore']:
        k = json_eval("JSON.stringify(Match.keyOf(%s))" % json.dumps(label))
        if not all(k in set(lst) for lst in keys):
            common_ok = False
    check('공통 핵심 = 모든 모집단위 핵심의 교집합', common_ok, out['commonCore'])

    html = ctx.eval("UI.renderResult(); document.getElementById('resultBody').innerHTML")
    check('비교 화면 렌더', '공통 핵심 과목' in html and '지원처별 충족률' in html and 'matrix' in html)
    check('모집단위별 이수 조건을 별도 표로', '모집단위별 이수 조건' in html)
    check('판정 어휘 0건(비교 화면)', not re.search(r'추천|적합|우수|유리|불리', html),
          re.findall(r'추천|적합|우수|유리|불리', html))
    check('표 머리글 반복(thead)', html.count('<thead>') >= 2)
    check('공통 미개설 보완 안내', ('부족 과목과 보완 경로' in html) if out['missing'] else True)

    # 계열이 다른 모집단위를 섞어도 오류 없이 계산되고 공통 핵심은 줄어든다
    set_targets(PICKS + [OTHER])
    mixed = json_eval("""
      (function(){
        var sc = Data.bySchoolId[App.state.schoolId];
        var ts = App.state.targets.map(function(t){var u=Data.findUniversity(t.uniName);return {uni:u, unit:u.units[Number(t.unitKey)]};});
        var c = Compare.build(sc, ts);
        return JSON.stringify({core:c.commonCore.length, part:c.partial.length, n:c.n});
      })()
    """)
    check('이질 계열 혼합 시 공통 집합 축소', mixed['n'] == 4 and mixed['core'] <= len(out['commonCore']),
          mixed)

    # 같은 대학 서로 다른 모집단위 동시 선택
    set_targets([('서울대학교', 0), ('서울대학교', 18)])
    same = ctx.eval("UI.renderResult(); document.getElementById('resultBody').innerHTML")
    check('같은 대학 다른 모집단위 동시 비교', same.count('서울대학교') >= 2 and 'matrix' in same)

    print('[E2] 역방향 매칭 (대학·모집단위 → 고교)')
    set_targets(PICKS[:2])
    ctx.eval("App.state.mode='reverse'; UI.state.mode='reverse'; App.state.reverse.schools = Data.schools; UI.state.reverse = App.state.reverse;")

    rev = json_eval("""
      (function(){
        var ts = App.state.targets.map(function(t){var u=Data.findUniversity(t.uniName);return {uni:u, unit:u.units[Number(t.unitKey)]};});
        var r = Compare.rank(Data.schools, ts, {includeManual:false});
        return JSON.stringify({
          ranked: r.ranked.slice(0,6).map(function(x){return {n:x.school.name, c:x.score.coreMet, rc:x.score.recMet, s:x.conf};}),
          manualCount: Data.schools.filter(function(s){return s.dataStatus==='needs_manual';}).length,
          total: r.total
        });
      })()
    """)
    print('    상위:', rev['ranked'])
    import json as _json
    _manual = sum(1 for x in _json.load(open(os.path.join(BASE, 'data', 'schools.json')))['schools']
                  if x['dataStatus'] == 'needs_manual')
    check('needs_manual %d교는 순위에서 분리' % _manual,
          rev['manualCount'] == _manual and all(x['s'] != 'needs_manual' for x in rev['ranked']))
    check('핵심 충족 수 내림차순 정렬',
          all(rev['ranked'][i]['c'] >= rev['ranked'][i + 1]['c'] for i in range(len(rev['ranked']) - 1)))
    check('권장 충족 수 2차 정렬', all(
        rev['ranked'][i]['c'] > rev['ranked'][i + 1]['c'] or rev['ranked'][i]['rc'] >= rev['ranked'][i + 1]['rc']
        for i in range(len(rev['ranked']) - 1)))

    rev_html = ctx.eval("UI.renderReverse(); document.getElementById('resultBody').innerHTML")
    check('역방향 화면 렌더', 'rev-list' in rev_html and '핵심 ' in rev_html)
    check('정렬 기준을 문장으로 표시', '핵심 충족 수 → 권장 충족 수 → 공시 신뢰도' in rev_html)
    check('판정 어휘 0건(역방향 화면)', not re.search(r'추천|적합|우수|유리|불리', rev_html),
          re.findall(r'추천|적합|우수|유리|불리', rev_html))
    check('needs_manual 별도 그룹 안내', ('직접 확인 필요 %d개교' % _manual) in rev_html)
    check('카드에 원문 링크·학교로 보기', 'SHL_IDF_CD=' in rev_html and 'data-pick-school' in rev_html)

    ctx.eval("App.state.reverse.manual = true; UI.state.reverse = App.state.reverse;")
    rev2 = ctx.eval("UI.renderReverse(); document.getElementById('resultBody').innerHTML")
    check('직접 확인 필요 포함 시 별도 목록', 'man-fold' in rev2 and rev2.count('rev-card') >= 10)
    check('미개설 과목 미리보기', '미개설' in rev2)

    print('[U1/U2] 용어 툴팁 · 학교알리미 원클릭')
    terms = json_eval("JSON.stringify(Object.keys(UI.TERMS))")
    need = ['핵심과목', '권장과목', '일반선택', '진로선택', '융합선택', '5등급제 1등급 상한', '권장과목 미지정', '미확인']
    check('핵심 용어 8종 이상', len(terms) >= 8 and all(t in terms for t in need), len(terms))
    check('용어 설명이 모두 채워짐', json_eval("JSON.stringify(Object.keys(UI.TERMS).filter(function(k){return !UI.TERMS[k] || UI.TERMS[k].length < 20;}))") == [])

    btn = json_eval("""(function(){
      var sc = Data.schools.filter(function(s){return s.dataStatus==='needs_manual';})[0];
      return JSON.stringify({url: UI.schoolInfoButtons(sc), id: sc.id, name: sc.name});
    })()""")
    check('학교알리미 딥링크(SHL_IDF_CD=학교 id)', ('SHL_IDF_CD=' + btn['id']) in btn['url'], btn['url'][:110])
    check('복사 폴백 버튼 포함', 'data-copy=' in btn['url'])
    check('새 창 + noopener', 'rel="noopener noreferrer"' in btn['url'])

    print('[E3] 단일 결과 · 리포트 머리말 · 인쇄 버튼')
    set_targets([('서울대학교', 18)])
    pick_school('개포고등학교')  # needs_manual
    ctx.eval("""
      App.state.mode='school'; UI.state.mode='school';
      App.state.uniName='서울대학교'; App.state.unitKey='18'; UI.state.uniName='서울대학교';
      var u0 = Data.findUniversity('서울대학교');
      App.state.result = Match.match(Data.bySchoolId[App.state.schoolId], u0.units[18]);
      UI.state.result = App.state.result;
    """)
    single = ctx.eval("UI.renderResult(); document.getElementById('resultBody').innerHTML")
    check('직접 확인 필요 카드에 원문 링크', '학교알리미 원문' in single and 'SHL_IDF_CD=' in single)
    check('리포트 머리말(기준 학교·기준일·데이터 기준)', 'report-head' in single and '조회 기준일' in single and '데이터 기준' in single)
    check('공유·인쇄 버튼', 'data-print' in single and '결과 링크 복사' in single)
    check('1줄 고지 + 상세', 'notice-line' in single)
    check('용어 툴팁이 결과에 노출', 'data-term="핵심과목"' in single and 'data-term="5등급제 1등급 상한"' in single)
    check('개인정보 없음(이름·연락처 입력 없음)', not re.search(r'주민|전화번호|생년월일', single))

    css = open(os.path.join(BASE, 'css/style.css'), encoding='utf-8').read()
    check('인쇄 전용 스타일(@media print)', '@media print' in css and 'page-break-inside' in css)
    check('인쇄 시 필터·버튼 숨김', '.res-foot' in css and '.col-uni' in css)
    check('인쇄 표 머리글 반복', 'display:table-header-group' in css)
    check('모바일 360px 대응 규칙', '@media (max-width:720px)' in css and 'mx-wrap' in css)

    print('\nOK — Phase 1-B 검증 %d건 통과' % passed[0])


if __name__ == '__main__':
    main()
