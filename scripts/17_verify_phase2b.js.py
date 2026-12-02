"""Phase 2-B(S1·S2·S3·U5) 검증 — V8(py_mini_racer)에서 실제 js/*.js 를 가짜 DOM 과 함께 실행한다."""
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
    title:'', disabled:false, onclick:null, dataset:{}, checked:false, style:{},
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
window.history = { replaceState: function(){}, pushState: function(){} };
window.matchMedia = function(){ return {matches:false, addEventListener:function(){}, addListener:function(){}}; };
window.scrollTo = function(){};
window.addEventListener = function(){};
var console = {log:function(){}, warn:function(){}, error:function(){}};
function setTimeout(f){ f(); }
"""

LOAD = r"""
Data.subjects = JSON.parse(SUBJECTS_JSON);
Data.schools = JSON.parse(SCHOOLS_JSON).schools;
Data.meta.schools = JSON.parse(SCHOOLS_JSON).meta;
Data.universities = JSON.parse(UNIS_JSON).universities;
Data.meta.universities = JSON.parse(UNIS_JSON).meta;
Data.remediation = JSON.parse(REM_JSON);
Remediation.set(Data.remediation);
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
  plan:[], view:'result', matrix:{filter:'all',sort:'default'},
  reverse:{area:'all', district:'all', kind:'all', manual:false, limit:50, schools:[]} },
  uploaded: [], currentSchool: function(){ return Data.bySchoolId[this.state.schoolId] || null; } };
window.App = App;
App.useUploadedSchool = function(){};
App.refreshAiButtons = function(){};
"""


def main():
    ctx = py_mini_racer.MiniRacer()
    ctx.eval(HARNESS)
    for f in ['store.js', 'match.js', 'data.js', 'compare.js', 'remediation.js', 'simulate.js', 'ui.js', 'ai.js']:
        ctx.eval(js(f))
    ctx.eval('var SCHOOLS_JSON = %s;' % data_json('schools.json'))
    ctx.eval('var UNIS_JSON = %s;' % data_json('universities.json'))
    ctx.eval('var SUBJECTS_JSON = %s;' % data_json('subjects.json'))
    ctx.eval('var REM_JSON = %s;' % data_json('remediation.json'))
    ctx.eval(LOAD)

    passed = [0]

    def check(label, cond, extra=''):
        assert cond, 'FAIL: ' + label + (' | ' + str(extra) if extra else '')
        passed[0] += 1
        print('  ✓', label, ('— ' + str(extra)) if extra else '')

    def j(code):
        return json.loads(ctx.eval(code))

    def pick(name):
        ctx.eval("(function(){var s=Data.schools.filter(function(x){return x.name===%s;})[0];"
                 "App.state.schoolId=s.id; UI.state.schoolId=s.id;})()" % json.dumps(name))

    def idx_of(name):
        return j("JSON.stringify((function(){var s=App.currentSchool();"
                 "for(var i=0;i<s.subjects.length;i++){if(s.subjects[i].name===%s)return i;}return -1;})())" % json.dumps(name))

    print('[S1] 수강 계획 시뮬레이터')
    pick('휘문고등학교')
    base = j("""JSON.stringify((function(){
      var s = App.currentSchool();
      var sim = Sim.build(s, [], []);
      return {terms: sim.byTerm.length, hasTerms: sim.hasTerms, subj: sim.subjectCount,
              zero: sim.byTerm.map(function(b){return b.count;})};
    })())""")
    check('학기 6개 귀속', base['terms'] == 6 and base['hasTerms'], base)
    check('빈 계획에서는 선택 0과목', sum(base['zero']) == 0)

    i1 = idx_of('미적분Ⅰ')
    i2 = idx_of('미적분Ⅱ')
    check('학기 귀속 과목 인덱스 확인', i1 >= 0 and i2 >= 0, (i1, i2))

    plan = j("""JSON.stringify((function(){
      var s = App.currentSchool();
      var sim = Sim.build(s, [%d, %d], []);
      return {count: sim.counts.subjects, credits: sim.counts.credits,
              order: sim.warnings.order.length,
              terms: sim.byTerm.filter(function(b){return b.count>0;}).map(function(b){return b.term;})};
    })())""" % (i1, i2))
    check('선택 2과목이 학기별로 배치', plan['count'] == 2 and plan['credits'] == 8, plan)
    check('미적분Ⅰ→Ⅱ 순서는 경고 없음', plan['order'] == 0, plan['order'])
    check('학기 위치(2-2, 3-1)', '2-2' in plan['terms'] and '3-1' in plan['terms'], plan['terms'])

    # 선수 순서 위반(합성 학교): 미적분Ⅱ가 2-1, 미적분Ⅰ이 2-2
    synth = j("""JSON.stringify((function(){
      var s = {name:'합성고', subjects:[
        {name:'미적분Ⅱ', gua:'수학', grades:[2], terms:['2-1'], conditional:true},
        {name:'미적분Ⅰ', gua:'수학', grades:[2], terms:['2-2'], conditional:false},
        {name:'경제', gua:'사회', grades:[2], terms:['2-1'], conditional:true},
        {name:'사회와 문화', gua:'사회', grades:[2], terms:['2-1'], conditional:true}
      ]};
      var sim = Sim.build(s, [0,1,2,3], []);
      return {order: sim.warnings.order, dup: sim.warnings.dup, low: sim.warnings.load.length};
    })())""")
    check('선수 과목 순서 위반 경고', len(synth['order']) == 1, synth['order'])
    check('같은 학기·교과 택1 2과목 경고', len(synth['dup']) == 1 and synth['dup'][0]['gua'] == '사회', synth['dup'])

    # 학기 과다
    over = j("""JSON.stringify((function(){
      var subs = [];
      for (var i=0;i<11;i++) subs.push({name:'과목'+i, gua:'과학', grades:[2], terms:['2-1'], conditional:false});
      var sim = Sim.build({name:'과다고', subjects:subs}, [0,1,2,3,4,5,6,7,8,9,10], []);
      return sim.warnings.load.map(function(l){return l.kind;});
    })())""")
    check('학기 과다 경고(11과목)', over == ['over'], over)

    # 커버리지 + 자동 배치
    ctx.eval("App.state.targets=[{uniName:'서울대학교', unitKey:'18'}];"
             "var u=Data.findUniversity('서울대학교');")
    cov = j("""JSON.stringify((function(){
      var s = App.currentSchool();
      var u = Data.findUniversity('서울대학교');
      var ts = [{uni:u, unit:u.units[18]}];
      var empty = Sim.build(s, [], ts).coverage[0];
      var filled = Sim.autoFill(s, [], ts);
      var after = Sim.build(s, filled.ids, ts).coverage[0];
      return {empty: empty.recSum, after: after.recSum, added: filled.added.length};
    })())""")
    check('계획이 비면 요구과목 확보 0', cov['empty']['met'] == 0 and cov['empty']['total'] > 0, cov['empty'])
    check('자동 배치가 요구 과목을 담는다', cov['added'] > 0, cov['added'])
    check('자동 배치 후 확보 증가', cov['after']['met'] > cov['empty']['met'], cov['after'])
    check('확보/추가/보완 3분류 합 = 전체',
          cov['after']['met'] + cov['after']['addable'] + cov['after']['path'] == cov['after']['total'], cov['after'])

    print('[S1] 화면·저장')
    ctx.eval("UI.state.plan = [%d, %d]; UI.state.planTargets = [{uni:Data.findUniversity('서울대학교'), unit:Data.findUniversity('서울대학교').units[18]}];" % (i1, i2))
    html = ctx.eval("UI.renderPlan(); document.getElementById('planCard').innerHTML")
    check('수강 설계 화면 렌더', '수강 계획 설계' in html and 'pl-terms' in html)
    check('학기별 선택 카드 6개', html.count('class="pl-term') >= 6, html.count('class="pl-term'))
    check('경고 3종 안내', '확인할 점' in html and '택1 그룹' in html)
    check('요구 과목 대비 시뮬레이션 표', '희망 모집단위 대비 확보 시뮬레이션' in html and '추가하면 확보' in html)
    check('판정 어휘 0건(수강 설계)', not re.search(r'추천|적합|우수|유리|불리|합격 가능|불합격입니다', html),
          re.findall(r'추천|적합|우수|유리|불리|합격 가능|불합격입니다', html))
    check('학점 가정 고지', '과목당 4학점' in html and '192학점' in html)

    ser = j("JSON.stringify([Sim.serializePlan([2,0,5]), Sim.parsePlan('2,0,5')])")
    check('계획 직렬화/복원', ser[0] == '2,0,5' and ser[1] == [2, 0, 5], ser)

    # 학기 귀속 없는 학교 안내
    noTerms = j("""JSON.stringify((function(){
      var s = {name:'무학기고', subjects:[{name:'물리학', gua:'과학', grades:[2], terms:[], conditional:false}]};
      var sim = Sim.build(s, [0], []);
      return {hasTerms: sim.hasTerms, noTerm: sim.noTerm.length};
    })())""")
    check('학기 귀속 미확인 학교는 학년 목록으로', noTerms['hasTerms'] is False and noTerms['noTerm'] == 1, noTerms)

    print('[S2] 보완 경로')
    seoul = j("""JSON.stringify((function(){
      var s = Data.schools.filter(function(x){return x.area==='서울';})[0];
      var r = Remediation.forSchool(s);
      return {region:r.region, ids:r.list.map(function(i){return i.id;})};
    })())""")
    check('서울 학교는 서울·전국 기관', seoul['region'] == '서울'
          and 'sen-collacampus' in seoul['ids'] and 'hscredit-sido' in seoul['ids'], seoul)
    check('경기 기관은 제외', 'goe-online' not in seoul['ids'], seoul['ids'])

    gyeonggi = j("""JSON.stringify((function(){
      var s = Data.schools.filter(function(x){return x.area==='경기';})[0];
      return Remediation.forSchool(s).list.map(function(i){return i.id;});
    })())""")
    check('경기 학교는 경기·전국 기관', 'goe-coCurr' in gyeonggi and 'hscredit-sido' in gyeonggi, gyeonggi)

    s = j("JSON.stringify((function(){var sc=Data.schools.filter(function(x){return x.area==='서울';})[0];return {html: Remediation.cardsHtml(['미적분Ⅱ','세포와 물질대사'], sc, {}), id: sc.id};})())")
    check('미개설 과목별 보완 카드', 'rem-card' in s['html'] and '미적분Ⅱ' in s['html'] and '세포와 물질대사' in s['html'])
    check('신청 시기·기관명 표시', '신청 시기' in s['html'] and '고교학점제 공식 홈페이지' in s['html'])
    check('기관 공고 확인 필요 고지', '기관 공고 확인 필요' in s['html'])
    check('링크 죽었을 때 검색 대체 경로', '검색으로 찾기' in s['html'] and 'search.naver.com' in s['html'])
    check('새 창 + noopener', s['html'].count('rel="noopener noreferrer"') >= 2)

    ctx.eval("UI.state.result = Match.match(App.currentSchool(), Data.findUniversity('서울대학교').units[18]);")
    phtml = ctx.eval("UI.renderPath(); document.getElementById('pathCard').innerHTML")
    check('보완 경로 탭 렌더', '보완 경로' in phtml and ('rem-card' in phtml or '미개설 과목이 없습니다' in phtml))

    print('[S3] 프롬프트·검증')
    ctx.eval("App.state.targets = []; App.state.uniName='서울대학교'; App.state.unitKey='18'; UI.state.uniName='서울대학교'; UI.state.unitKey='18';")
    f1 = j("JSON.stringify(UI.briefFacts())")
    check('비교 목록 없이 단일 선택도 사실 묶음', f1 and len(f1['targets']) == 1, f1 and len(f1['targets']))
    ctx.eval("App.state.targets = [{uniName:'서울대학교', unitKey:'18'},{uniName:'경희대학교', unitKey:'1'}]; UI.state.targets = App.state.targets;")

    facts = j("JSON.stringify(UI.briefFacts())")
    check('브리핑 사실 묶음 생성', facts and facts['targets'] and facts['school'], list(facts.keys()) if facts else None)

    prompt = ctx.eval("AI.buildPrompt(JSON.parse(%s))" % json.dumps(json.dumps(facts)))
    check('FACT/RULES/TASK 3블록', '[FACTS]' in prompt and '[RULES]' in prompt and '[TASK]' in prompt)
    check('사실 고정 지시 포함', 'FACTS 블록에 없는' in prompt)
    check('판정 어휘 금지 지시', '판정·평가 표현을 쓰지 않는다' in prompt)
    check('프롬프트 버전 표기', ctx.eval('AI.PROMPT_VERSION') == 'phase2b-1.0.0')

    fake = j("JSON.stringify((function(){var f=JSON.parse(%s);var known={};"
             "(f.targets||[]).forEach(function(t){(t.subjects||[]).forEach(function(s){known[Match.keyOf(s.name)]=1;});});"
             "var pick=null;Data.subjects.subjects.forEach(function(x){if(pick)return;"
             "if((x.schools||0)<3)return;if(x.name.length<3)return;"
             "if(!/[가-힣]/.test(x.name))return;if(!/^[가-힣A-Za-z]/.test(x.name))return;"
             "if(['국어','수학','영어','사회','과학','역사','지리','윤리','정보','교양'].indexOf(x.name)>=0)return;"
             "if(!known[Match.keyOf(x.name)])pick=x.name;});return pick;})())" % json.dumps(json.dumps(facts)))
    check('검증용 미등장 과목 확보', bool(fake), fake)

    bad = '이 학교는 %s 과목을 개설합니다. 핵심 9/9를 확보했습니다. 이 선택이 유리합니다.' % fake
    v = j("JSON.stringify(AI.validate(%s, JSON.parse(%s)))" % (json.dumps(bad), json.dumps(json.dumps(facts))))
    check('FACTS에 없는 과목 검출', fake in v['unknownSubjects'], v['unknownSubjects'])
    check('수치 불일치 검출', v['numbers'], v['numbers'])
    check('금지 어휘 검출', '유리' in v['banned'], v['banned'])

    good = '이 학교는 희망 모집단위 %d곳을 함께 비교했습니다. 권장 %d/%d를 확보했습니다. 합격 가능성은 판단하지 않습니다.' % (
        len(facts['targets']),
        facts['targets'][0]['recommended']['met'], facts['targets'][0]['recommended']['total'])
    v2 = j("JSON.stringify(AI.validate(%s, JSON.parse(%s)))" % (json.dumps(good), json.dumps(json.dumps(facts))))
    check('정상 문장은 수치·어휘 통과', not v2['numbers'] and not v2['banned'], v2)
    check('부정·고지 문장은 금지 어휘로 보지 않음', '합격 가능' not in v2['banned'], v2['banned'])
    check('검증 결과 화면 문구', '검증 통과' in ctx.eval("AI.validateHtml(JSON.parse(%s))" % json.dumps(json.dumps(v2))))

    print('[U5] 매트릭스 필터·정렬')
    ctx.eval("""(function(){
      App.state.targets=[{uniName:'서울대학교',unitKey:'18'},{uniName:'경희대학교',unitKey:'1'},{uniName:'광운대학교',unitKey:'1'}];
      UI.state.schoolId=App.state.schoolId; UI.state.targets=App.state.targets;
      UI.state.matrix={filter:'all',sort:'default'};
    })()""")
    html2 = ctx.eval("UI.renderResult(); document.getElementById('resultBody').innerHTML")
    check('매트릭스 필터 UI', 'data-mx-filter="missing"' in html2 and 'mxSort' in html2)
    check('열별 요약 행', 'mx-sum-row' in html2 and 'tfoot' in html2)
    check('표 caption', '<caption' in html2)

    counts = j("""JSON.stringify((function(){
      UI.state.matrix={filter:'all',sort:'default'};
      var s=App.currentSchool();var us=App.state.targets.map(function(t){var u=Data.findUniversity(t.uniName);return {uni:u,unit:u.units[Number(t.unitKey)]};});
      var c=Compare.build(s,us);var all=c.rows.length;
      UI.state.matrix={filter:'missing',sort:'default'};
      var mis=c.rows.filter(function(r){return r.unmet>0;}).length;
      UI.state.matrix={filter:'core',sort:'default'};
      var core=c.rows.filter(function(r){return r.allCore;}).length;
      UI.state.matrix={filter:'all',sort:'name'};
      var n=UI.matrixRows(c.rows).map(function(r){return r.label;});
      var sorted=n.slice().sort(function(a,b){return a.localeCompare(b,'ko');});
      UI.state.matrix={filter:'all',sort:'default'};
      return {all:all,mis:mis,core:core,nameOk:JSON.stringify(n)===JSON.stringify(sorted)};
    })())""")
    check('필터: 미개설만', counts['mis'] < counts['all'], counts)
    check('필터: 공통 핵심만', counts['core'] <= counts['all'], counts)
    check('정렬: 과목명 가나다', counts['nameOk'], counts)

    html3 = ctx.eval("UI.renderResult(); document.getElementById('resultBody').innerHTML")
    check('비교 결과에 AI·인쇄 버튼', 'btnAi' in html3 and 'data-print' in html3)

    print('\nOK — Phase 2-B 엔진/화면 검증 %d건 통과' % passed[0])


if __name__ == '__main__':
    main()
