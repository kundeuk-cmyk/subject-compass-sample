"""헤드리스 검증 — 브라우저를 띄울 수 없는 환경이라, 실제 js/*.js 를 V8(py_mini_racer)에서
가짜 DOM 과 함께 실행해 데이터 로드·대학 목록·모집단위·결과 렌더링 경로를 확인한다."""
import json
import os
import re

from py_mini_racer import py_mini_racer

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'


def js_file(name):
    return open(os.path.join(BASE, 'js', name), encoding='utf-8').read()


HARNESS = r"""
var __els = {};
function el(id){
  if(!__els[id]) __els[id] = {id:id, innerHTML:'', textContent:'', value:'', hidden:false,
    title:'', disabled:false, onclick:null, dataset:{}};
  return __els[id];
}
var document = {
  getElementById: el,
  querySelectorAll: function(){ return []; },
  querySelector: function(){ return null; },
  addEventListener: function(){}
};
var localStorage = { _d:{}, getItem:function(k){return this._d[k]||null;}, setItem:function(k,v){this._d[k]=v;}, removeItem:function(k){delete this._d[k];} };
var navigator = { clipboard: null };
var window = this;
window.document = document; window.localStorage = localStorage; window.navigator = navigator;
var console = {log:function(){}, warn:function(){}, error:function(){}};
function setTimeout(f){ f(); }
"""

LOAD = r"""
var schools = JSON.parse(SCHOOLS_JSON);
var unis = JSON.parse(UNIS_JSON);
var subjects = JSON.parse(SUBJECTS_JSON);
Data.subjects = subjects;
Data.schools = schools.schools || [];
Data.meta.schools = schools.meta || {};
Data.universities = unis.universities || [];
Data.meta.universities = unis.meta || {};
Data.schools.forEach(function (sc) {
  Data.bySchoolId[sc.id] = sc;
  sc._search = [sc.name, sc.address, sc.name.replace(/고등학교$/,'고')].join(' ').toLowerCase();
  sc._subjKeys = {};
  (sc.subjects || []).forEach(function (x) { sc._subjKeys[Match.keyOf(x.name)] = {name:x.name, grades:x.grades||[], conditional:!!x.conditional}; });
});
Data.universities.forEach(function (uni) {
  uni._unitIndex = {};
  (uni.units || []).forEach(function (unit, i) { uni._unitIndex[unit.unit + '|' + i] = unit; });
});
Data.loaded = true;
var App = { state: { schoolId: null, uniName: null, unitKey: null } };
window.App = App;
"""


def main():
    ctx = py_mini_racer.MiniRacer()
    ctx.eval(HARNESS)
    for f in ['js/match.js', 'js/store.js', 'js/data.js', 'js/ui.js']:
        ctx.eval(open(os.path.join(BASE, f), encoding='utf-8').read())
    ctx.eval('var SCHOOLS_JSON = %s;' % json.dumps(json.dumps(json.load(open(os.path.join(BASE, 'data/schools.json'))), ensure_ascii=False)))
    ctx.eval('var UNIS_JSON = %s;' % json.dumps(json.dumps(json.load(open(os.path.join(BASE, 'data/universities.json'))), ensure_ascii=False)))
    ctx.eval('var SUBJECTS_JSON = %s;' % json.dumps(json.dumps(json.load(open(os.path.join(BASE, 'data/subjects.json'))), ensure_ascii=False)))
    ctx.eval(LOAD)

    # 1) 대학 목록 렌더
    ctx.eval("UI.renderUniSelect();")
    html = ctx.eval("document.getElementById('uniSelect').innerHTML")
    n_opt = html.count('<option')
    n_grp = html.count('<optgroup')
    print('대학 목록 옵션', n_opt - 1, '그룹', n_grp)
    assert n_opt - 1 == 206, n_opt
    assert n_grp == 17, n_grp
    assert '한국과학기술원' in html and '연세대학교 (33)' in html
    assert '권장과목 미지정' in html and '미확인' in html

    # 2) 검색 필터
    ctx.eval("document.getElementById('uniSearch').value='카이스트'; UI.renderUniSelect();")
    h2 = ctx.eval("document.getElementById('uniSelect').innerHTML")
    print('카이스트 검색 →', re.findall(r'>([^<>]+)</option>', h2))
    ctx.eval("document.getElementById('uniSearch').value='한국외대'; UI.renderUniSelect();")
    h3 = ctx.eval("document.getElementById('uniSelect').innerHTML")
    print('한국외대 검색 →', re.findall(r'>([^<>]+)</option>', h3))
    assert '한국외국어대학교' in h3
    ctx.eval("document.getElementById('uniSearch').value=''; UI.renderUniSelect();")

    # 3) 모집단위 목록 (연세대)
    ctx.eval("App.state.uniName='연세대학교'; UI.renderUnitSelect();")
    uh = ctx.eval("document.getElementById('unitSelect').innerHTML")
    print('연세대 모집단위', uh.count('<option') - 1, '| note:', ctx.eval("document.getElementById('unitNote').innerHTML")[:120])
    assert uh.count('<option') - 1 == 33

    # 4) 미확인 대학 선택 → 안내 화면
    ctx.eval("App.state.uniName='한국과학기술원'; UI.renderUnitSelect();")
    print('KAIST unit note:', re.sub('<[^>]+>', '', ctx.eval("document.getElementById('unitNote').innerHTML"))[:120])
    kaist = json.load(open(os.path.join(BASE, 'data/universities.json')))
    uni = [u for u in kaist['universities'] if u['name'] == '한국과학기술원'][0]
    ctx.eval("var KAIST = %s;" % json.dumps(json.dumps(uni, ensure_ascii=False)))
    ctx.eval("UI.renderNoUnits(KAIST);")
    body = ctx.eval("document.getElementById('resultBody').innerHTML")
    print('미확인 안내:', re.sub('<[^>]+>', ' ', body)[:160].strip())
    assert '미확인' in body and '이수 제한 없음' in body

    # 5) 실제 매칭 (학교 × 연세대 모집단위)
    out = ctx.eval("""
      (function(){
        var sc = Data.schools[0];
        var uni = Data.findUniversity('연세대학교');
        var unit = uni.units[1];
        var r = Match.match(sc, unit);
        return JSON.stringify({school: sc.name, unit: unit.unit, core: r.coreSum, rec: r.recSum,
          rows: r.core.concat(r.rec).map(function(x){return x.label+':'+x.status;})});
      })()
    """)
    print('매칭', out)

    # 5b) 개설이 실제로 잡히는지 (경기고 × 서울대 물리·천문학부)
    ok = ctx.eval("""
      (function(){
        var sc = Data.schools.filter(function(x){return x.name==='경기고등학교';})[0];
        var uni = Data.findUniversity('서울대학교');
        var unit = uni.units.filter(function(u){return (u.coreSubjects||[]).length;})[0];
        var r = Match.match(sc, unit);
        return JSON.stringify({unit: unit.unit, met: r.coreSum.met + r.recSum.met, total: r.totalSum.total});
      })()
    """)
    print('매칭3(경기고)', ok)
    assert json.loads(ok)['met'] > 0

    # 6) 대교협 45개교 모집단위 하나도 매칭 (핵심과목 포함)
    out2 = ctx.eval("""
      (function(){
        var sc = Data.schools[0];
        var uni = Data.findUniversity('서울대학교');
        var unit = uni.units.find(function(u){return (u.coreSubjects||[]).length;});
        var r = Match.match(sc, unit);
        return JSON.stringify({unit: unit.unit, core: r.coreSum, rec: r.recSum});
      })()
    """)
    print('매칭2', out2)
    print('OK — 모든 확인 통과')


if __name__ == '__main__':
    main()
