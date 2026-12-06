/* U4 — 모바일 3스텝 위자드 + 하단 고정 요약 바
 *
 *   ① 학교 선택 → ② 희망 대학·학과(최대 5곳) → ③ 결과·수강 설계
 *   - 768px 이하에서만 동작합니다. 데스크톱은 기존 3열(좌:학교·가운데:대학·우:결과) 흐름을 유지합니다.
 *   - 스텝 이동은 브라우저 히스토리에 쌓여 '뒤로가기'로 이전 단계로 돌아옵니다.
 *   - 하단 고정 바는 어느 스텝에서도 선택 학교·담은 모집단위 수·핵심 충족 수를 보여 줍니다.
 */
(function (global) {
  'use strict';

  var esc = global.Util.esc;

  var W = {
    step: 1,
    mq: null,
    bound: false
  };

  function isMobile() {
    if (W.mq) return W.mq.matches;
    return global.innerWidth <= 768;
  }

  function cols() {
    return {
      1: document.querySelector('.col-school'),
      2: document.querySelector('.col-uni'),
      3: document.querySelector('.col-result')
    };
  }

  function stepButtons() {
    return Array.prototype.slice.call(document.querySelectorAll('#stepbar [data-step]'));
  }

  W.setStep = function (n, opts) {
    opts = opts || {};
    n = Math.max(1, Math.min(3, Number(n) || 1));
    W.step = n;
    document.body.setAttribute('data-wstep', String(n));

    stepButtons().forEach(function (b) {
      var s = Number(b.dataset.step);
      b.classList.toggle('is-on', s === n);
      b.classList.toggle('is-done', s < n);
      if (s === n) b.setAttribute('aria-current', 'step');
      else b.removeAttribute('aria-current');
      b.setAttribute('aria-selected', s === n ? 'true' : 'false');
    });

    if (opts.push && global.history && global.history.pushState) {
      try { global.history.pushState({ wstep: n }, ''); } catch (e) { /* 무시 */ }
    } else if (global.history && global.history.replaceState) {
      /* 자동 진행은 현재 히스토리 항목의 스텝만 갱신한다(뒤로가기 대상이 어긋나지 않게) */
      try { global.history.replaceState({ wstep: n }, ''); } catch (e) { /* 무시 */ }
    }
    if (isMobile() && opts.scroll !== false) W.scrollTop();
    W.update();
  };

  W.isMobile = function () { return isMobile(); };

  /* 진행 표시: 현재 스텝은 그대로 두고, maxStep 까지 완료 표시 */
  W.markProgress = function (maxStep) {
    stepButtons().forEach(function (b) {
      var s = Number(b.dataset.step);
      if (s === W.step) return;
      b.classList.toggle('is-done', s <= Number(maxStep));
    });
  };

  W.scrollTop = function () {
    var panel = document.getElementById('match');
    if (!panel) return;
    var top = panel.getBoundingClientRect().top + global.pageYOffset - 62;
    global.scrollTo({ top: Math.max(0, top), behavior: 'smooth' });
  };

  /* 하단 요약 바 갱신 */
  W.update = function () {
    var bar = document.getElementById('mobileBar');
    if (!bar) return;
    var app = global.App;
    if (!app) return;
    var mode = app.state.mode;
    var targetCount = (app.state.targets || []).length;
    bar.hidden = !isMobile() || mode === 'reverse';

    var school = app.currentSchool ? app.currentSchool() : null;
    var snow = document.getElementById('mbarSchool');
    var sum = document.getElementById('mbarSum');
    var btn = document.getElementById('mbarBtn');
    if (!snow || !sum || !btn) return;

    snow.textContent = school ? school.name : '학교를 선택하세요';

    var metTxt = '–';
    if (school && app.state.result) {
      metTxt = app.state.result.coreSum.met + '/' + app.state.result.coreSum.total;
    } else if (school && targetCount > 1 && global.Compare) {
      var targets = (app.state.targets || []).map(function (t) {
        var uni = global.Data.findUniversity(t.uniName);
        var unit = uni && uni.units ? uni.units[Number(t.unitKey)] : null;
        return uni && unit ? { uni: uni, unit: unit } : null;
      }).filter(Boolean);
      if (targets.length > 1) {
        var cmp = global.Compare.build(school, targets);
        metTxt = cmp.summary.commonCoreMet + '/' + cmp.summary.commonCoreTotal;
      }
    }
    sum.textContent = '희망 ' + targetCount + '/5 · 핵심 충족 ' + metTxt;

    if (W.step === 1) {
      btn.textContent = school ? '다음 · 대학 선택' : '학교를 먼저 선택';
      btn.disabled = !school;
    } else if (W.step === 2) {
      btn.textContent = '결과 보기';
      btn.disabled = !school;
    } else {
      var inPlan = document.body.getAttribute('data-view') === 'plan';
      btn.textContent = inPlan ? '매칭 결과 보기' : '수강 설계 열기';
      btn.disabled = !school;
    }
    btn.setAttribute('data-mbar-step', String(W.step));
  };

  W.onBarClick = function () {
    var app = global.App;
    if (!app || !app.currentSchool()) {
      global.Util.toast('먼저 학교를 선택하세요');
      W.setStep(1);
      return;
    }
    if (W.step === 1) W.setStep(2, { push: true });
    else if (W.step === 2) W.setStep(3, { push: true });
    else if (global.App && global.App.setView) {
      global.App.setView(document.body.getAttribute('data-view') === 'plan' ? 'result' : 'plan');
    }
  };

  W.onStepClick = function (n) {
    if (isMobile()) {
      if (n > 1 && global.App && !global.App.currentSchool()) {
        global.Util.toast('학교를 먼저 선택하세요');
        W.setStep(1, { push: true });
        return;
      }
      W.setStep(n, { push: true });
      return;
    }
    var col = cols()[Number(n)];
    if (col && col.scrollIntoView) col.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  W.init = function () {
    if (W.bound) return;
    W.bound = true;
    if (global.matchMedia) {
      W.mq = global.matchMedia('(max-width: 768px)');
      var onMq = function () { W.setStep(W.step, { scroll: false }); };
      if (W.mq.addEventListener) W.mq.addEventListener('change', onMq);
      else if (W.mq.addListener) W.mq.addListener(onMq);
    }
    stepButtons().forEach(function (b) {
      b.addEventListener('click', function () { W.onStepClick(Number(b.dataset.step)); });
    });
    var bar = document.getElementById('mbarBtn');
    if (bar) bar.addEventListener('click', W.onBarClick);

    /* 뒤로가기 → 이전 스텝 */
    if (global.history && global.history.replaceState) {
      try { global.history.replaceState({ wstep: W.step }, ''); } catch (e) { /* 무시 */ }
    }
    global.addEventListener('popstate', function (e) {
      var n = e.state && e.state.wstep ? e.state.wstep : 1;
      W.setStep(n, { scroll: false });
    });

    /* 해시로 드러난 앵커(#about 등)로 이동할 때는 위자드를 건드리지 않는다 */
    W.setStep(1, { scroll: false });
  };

  global.Wizard = W;
})(window);
