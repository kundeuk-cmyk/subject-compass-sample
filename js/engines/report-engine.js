(function (global) {
  'use strict';

  /**
   * W3-06: 비LLM 결정적 상담 보고서 생성 엔진 (DOM 비의존).
   * - 외부 LLM 없이 실데이터 분석 결과만으로 구조화된 상담 보고서(HTML / Markdown / PlainText) 생성
   * - 학교 편제 버전 · 대학 대입자료 버전 · 정책 버전 · 원문 출처 · 미확인/확인 불가 항목 명시
   * - 상담 메모(localMemo)는 보고서 본문·인쇄에만 선택 포함하며 공유 URL 페이로드(buildShareablePayload)에서는 완전 제외
   * - 금지 어휘(합격 예측, 당락, 추천, 적합, 우수, 유리, 불리) 노출 0건
   */
  var FORBIDDEN_TERMS = ['합격 예측', '당락', '추천', '적합', '우수', '유리', '불리'];

  function escHtml(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function assertNoForbiddenTerms(text) {
    var src = String(text || '');
    var found = [];
    for (var i = 0; i < FORBIDDEN_TERMS.length; i++) {
      if (src.indexOf(FORBIDDEN_TERMS[i]) !== -1) {
        found.push(FORBIDDEN_TERMS[i]);
      }
    }
    if (found.length) {
      throw new Error('Forbidden terms detected in report output: ' + found.join(', '));
    }
    return true;
  }

  function buildShareablePayload(context) {
    context = context || {};
    var school = context.school || null;
    var targets = Array.isArray(context.targets) ? context.targets : [];
    // 상담 메모(memoText) · 자유 텍스트(freeText) · API 키는 절대 포함하지 않음
    return {
      v: 2,
      s: school ? school.id : null,
      c: context.cohortYear ? String(context.cohortYear) : (school && school.cohortYear ? String(school.cohortYear) : '2025'),
      u: targets.map(function (t) {
        return {
          uniId: (t.uni && t.uni.id) || t.uniId || '',
          unitId: (t.unit && t.unit.unitId) || t.unitId || ''
        };
      }),
      plan: context.semesterPlan || null
    };
  }

  function collectUnverifiedItems(ctx) {
    var items = [];
    var school = ctx.school || null;
    var analyses = Array.isArray(ctx.matchAnalyses) ? ctx.matchAnalyses : (ctx.matchAnalysis ? [ctx.matchAnalysis] : []);
    var feasibility = ctx.feasibility || null;
    var planVal = ctx.planValidation || null;

    if (school && school.dataStatus !== 'verified') {
      items.push('학교 교육과정 편제 상태가 "' + school.dataStatus + '"로 확인 범위 밖 과목은 미개설로 단정하지 않고 확인 불가로 유지합니다.');
    }
    if (school && school.groupExtractionStatus === 'not_extracted') {
      items.push('선택군(택N) 제약 정보가 공시 원문에서 완전히 추출되지 않았습니다.');
    }
    analyses.forEach(function (a) {
      if (a.admissionResolution && a.admissionResolution.isReferenceFallback) {
        items.push((a.uniName || '') + ': 목표 대입년도(' + a.admissionResolution.targetAdmissionYear + ') 자료 미공시로 ' + a.admissionResolution.resolvedAdmissionYear + '학년도 참고 기준을 표시합니다.');
      }
      var unavail = (a.core || []).concat(a.rec || []).filter(function (x) { return x.offeringStatus === 'data_unavailable'; });
      if (unavail.length) {
        items.push((a.unitName || '모집단위') + ' 중 확인 불가 과목 ' + unavail.length + '건: ' + unavail.map(function (x) { return x.label; }).join(', '));
      }
      var hasUnverifiedClass = (a.core || []).concat(a.rec || []).some(function (x) { return x.actualClassStatus === 'unverified'; });
      var hasVerifiedClass = (a.core || []).concat(a.rec || []).some(function (x) { return x.actualClassStatus === 'verified_opened'; });
      var hasRefHistoryClass = (a.core || []).concat(a.rec || []).some(function (x) {
        return x.actualClassStatus !== 'verified_opened' && Array.isArray(x.otherTermObservations) && x.otherTermObservations.length > 0;
      });
      if (hasUnverifiedClass) {
        if (school && school.neis && school.neis.mappedStatus === 'mapped' && (school.neis.timetableSubjectCount || 0) > 0) {
          items.push('NEIS 시간표(기준일 ' + (school.neis.referenceDate || '-') + ') 입학년도·학기 엄격 교차검증 결과 ' +
            (hasVerifiedClass ? '일부 과목의 해당 입학년도·학기 수업 개설을 확인했으며, ' : '') +
            (hasRefHistoryClass ? '타 연도·학기 참고 수업이력만 확인된 과목은 해당 학기 개설확정에서 제외했고, ' : '') +
            '시간표 미관측 과목은 공시 편제표를 유지하며 미편성·폐강으로 단정하지 않습니다.');
        } else {
          items.push('실제 학기별 수업 개설(NEIS 시간표 대조) 여부는 미확인 상태이며 공시 편제 기준으로 분석되었습니다.');
        }
      }
    });
    if (feasibility && (feasibility.feasibilityStatus === 'indeterminate' || feasibility.feasibilityStatus === 'search_incomplete')) {
      items.push('동시 수강 가능성 판정 상태: ' + feasibility.feasibilityStatus + ' (추가 원문 확인 필요)');
    }
    if (planVal && planVal.creditValidation && planVal.creditValidation.unconfirmedCreditsCount > 0) {
      items.push('학점 정보 미확인 과목 ' + planVal.creditValidation.unconfirmedCreditsCount + '개 포함(임의 확정 제외)');
    }
    return items;
  }

  function buildReportModel(ctx) {
    ctx = ctx || {};
    var school = ctx.school || {};
    var analyses = Array.isArray(ctx.matchAnalyses) ? ctx.matchAnalyses : (ctx.matchAnalysis ? [ctx.matchAnalysis] : []);
    var firstAnal = analyses[0] || {};
    var prov = firstAnal.provenance || {};

    var versions = {
      serviceVersion: 'V2.0 Beta',
      dataReferenceDate: '2026-12-06',
      generatedAt: ctx.generatedAt || new Date().toISOString().slice(0, 10),
      schoolCurriculumVersion: prov.schoolCurriculumVersion || ((ctx.cohortYear || school.cohortYear || '미확인') + '학년도 입학생 편제'),
      universityAdmissionVersion: prov.universityAdmissionVersion || '2028학년도 대입 기준',
      policyVersion: (ctx.policySummary && ctx.policySummary.policyVersion) || prov.policyVersion || '2026.2'
    };
    var betaNotice = '본 보고서는 과목나침반 V2.0 Beta(데이터 기준일 2026-12-06)에서 공시·입학처·NEIS 자료를 바탕으로 생성되었습니다. 자동 추출 과정의 누락 가능성이 있으므로 최종 교육과정 설계·진학 의사결정 전 반드시 해당 고교 교육과정 편제표와 대학 입학처 공식 원문을 직접 확인하시기 바랍니다.';

    var sources = [];
    if (school.homepage || school.sourceFile) {
      sources.push({
        kind: '고등학교 교육과정 편성표',
        title: school.sourceFile || ((school.name || '') + ' 공시 편제'),
        url: school.homepage || '',
        verifiedAt: versions.generatedAt
      });
    }
    if (school.neis && school.neis.mappedStatus === 'mapped') {
      sources.push({
        kind: 'NEIS 실제 시간표',
        title: '나이스 교육정보 개방 포털 hisTimetable (' + (school.neis.atptCode || '') + '/' + (school.neis.schoolCode || '') + ')',
        pageOrRow: (school.neis.termsCollected || []).join(', '),
        url: 'https://open.neis.go.kr/',
        verifiedAt: school.neis.referenceDate || versions.generatedAt
      });
    }
    analyses.forEach(function (a) {
      if (a.provenance && a.provenance.universitySource && a.provenance.universitySource.sourceTitle) {
        sources.push({
          kind: '대학 교과 이수 안내',
          title: (a.uniName || '') + ' — ' + a.provenance.universitySource.sourceTitle,
          pageOrRow: (a.provenance.universitySource.sourcePage || '') + ' ' + (a.provenance.universitySource.rawRowRef || ''),
          url: a.provenance.universitySource.sourceUrl || '',
          verifiedAt: a.provenance.universitySource.verifiedDate || ''
        });
      }
    });

    var unverifiedItems = collectUnverifiedItems(ctx);

    var targetSummaries = analyses.map(function (a) {
      var coreOffered = (a.core || []).filter(function (x) { return x.offeringStatus === 'offered_confirmed'; });
      var coreMissing = (a.core || []).filter(function (x) { return x.offeringStatus === 'not_offered_confirmed'; });
      var coreUnavailable = (a.core || []).filter(function (x) { return x.offeringStatus === 'data_unavailable'; });
      var recOffered = (a.rec || []).filter(function (x) { return x.offeringStatus === 'offered_confirmed'; });
      var recMissing = (a.rec || []).filter(function (x) { return x.offeringStatus === 'not_offered_confirmed'; });
      return {
        uniName: a.uniName || '',
        unitName: a.unitName || '',
        coreTotal: (a.core || []).length,
        coreOffered: coreOffered.map(function (x) { return x.matchedName || x.label; }),
        coreNotOffered: coreMissing.map(function (x) { return x.label; }),
        coreUnavailable: coreUnavailable.map(function (x) { return x.label; }),
        recTotal: (a.rec || []).length,
        recOffered: recOffered.map(function (x) { return x.matchedName || x.label; }),
        recNotOffered: recMissing.map(function (x) { return x.label; }),
        conditionalSubjects: (a.core || []).concat(a.rec || []).filter(function (x) { return x.conditionalOrConstrained; }).map(function (x) { return x.matchedName || x.label; })
      };
    });

    var model = {
      title: (ctx.scenarioTitle || '진학 교육과정 설계 분석 보고서'),
      mode: 'offline_deterministic_non_llm',
      serviceVersion: versions.serviceVersion,
      dataReferenceDate: versions.dataReferenceDate,
      betaNotice: betaNotice,
      versions: versions,
      school: {
        id: school.id || null,
        name: school.name || '미선택',
        area: school.area || '',
        district: school.district || '',
        kind: school.kind || '',
        dataStatus: school.dataStatus || 'needs_manual'
      },
      neisSummary: (school.neis && school.neis.mappedStatus === 'mapped') ? {
        referenceDate: school.neis.referenceDate || versions.generatedAt,
        atptCode: school.neis.atptCode || '',
        schoolCode: school.neis.schoolCode || '',
        totalClasses: school.neis.totalClasses || 0,
        exactMatchedCount: school.neis.exactMatchedCount != null ? school.neis.exactMatchedCount : (school.neis.matchedCurriculumCount || 0),
        referenceHistoryCount: school.neis.referenceHistoryCount || 0,
        matchedCurriculumCount: school.neis.exactMatchedCount != null ? school.neis.exactMatchedCount : (school.neis.matchedCurriculumCount || 0),
        timetableSubjectCount: school.neis.timetableSubjectCount || 0,
        neisOnlyCount: (school.neis.neisOnlySubjects || []).length
      } : null,
      targets: targetSummaries,
      feasibility: ctx.feasibility || null,
      planValidation: ctx.planValidation || null,
      remediation: ctx.remediationGuide || null,
      unverifiedItems: unverifiedItems,
      sources: sources,
      localMemo: ctx.memoText ? String(ctx.memoText) : '',
      memoPrivacyNotice: '상담 메모는 현재 브라우저 로컬 저장소에만 보관되며 공유 링크와 외부 전송 대상에 포함되지 않습니다.'
    };

    return model;
  }

  function toMarkdown(model) {
    var m = model || {};
    var lines = [
      '# ' + (m.title || '교육과정 설계 분석 보고서'),
      '',
      '- **서비스 버전**: ' + (m.serviceVersion || 'V2.0 Beta') + ' (데이터 기준일: ' + (m.dataReferenceDate || '2026-12-06') + ')',
      '- **생성 방식**: 데이터 기반 결정적 분석(비LLM 오프라인 생성)',
      '- **학교 편제 기준**: ' + ((m.versions && m.versions.schoolCurriculumVersion) || '-'),
      '- **대학 입학안내 기준**: ' + ((m.versions && m.versions.universityAdmissionVersion) || '-'),
      '- **교육정책 버전**: ' + ((m.versions && m.versions.policyVersion) || '-') + ' (작성일: ' + ((m.versions && m.versions.generatedAt) || '') + ')',
      '- **원문 확인 안내**: ' + (m.betaNotice || ''),
      '',
      '## 1. 대상 고등학교 개요',
      '- 학교명: **' + (m.school ? m.school.name : '') + '** (' + (m.school ? (m.school.area + ' ' + m.school.district + ' · ' + m.school.kind) : '') + ')',
      '- 공시 자료 상태: `' + (m.school ? m.school.dataStatus : '') + '`',
      (m.neisSummary ? ('- NEIS 시간표 교차검증 (기준일 ' + m.neisSummary.referenceDate + ' · 학교코드 `' + m.neisSummary.atptCode + '/' + m.neisSummary.schoolCode + '` · 학급 ' + m.neisSummary.totalClasses + '개): 입학년도·학기 개설확인 ' + m.neisSummary.exactMatchedCount + '과목 / 타 연도·학기 참고이력 ' + (m.neisSummary.referenceHistoryCount || 0) + '과목 / 시간표 단독 관측 ' + m.neisSummary.neisOnlyCount + '과목') : ''),
      '',
      '## 2. 희망 대학·모집단위별 교과 편성 대조'
    ];
    (m.targets || []).forEach(function (t, i) {
      lines.push('### ' + (i + 1) + '. ' + t.uniName + ' ' + t.unitName);
      lines.push('- 핵심과목 편성 확인 (' + t.coreOffered.length + '/' + t.coreTotal + '): ' + (t.coreOffered.join(', ') || '없음'));
      lines.push('- 핵심과목 미편성 확인: ' + (t.coreNotOffered.join(', ') || '없음'));
      if (t.coreUnavailable.length) lines.push('- 핵심과목 확인 불가: ' + t.coreUnavailable.join(', '));
      lines.push('- 교과 안내 과목 편성 확인 (' + t.recOffered.length + '/' + t.recTotal + '): ' + (t.recOffered.join(', ') || '없음'));
      if (t.conditionalSubjects.length) lines.push('- 조건부/선택군 제한 과목: ' + t.conditionalSubjects.join(', '));
    });

    if (m.feasibility) {
      lines.push('', '## 3. 동시 수강 가능성 및 제약 분석');
      lines.push('- 판정 상태: `' + m.feasibility.feasibilityStatus + '`');
      (m.feasibility.conflicts || []).forEach(function (c) { lines.push('- 충돌: ' + c.message); });
      (m.feasibility.warnings || []).forEach(function (w) { lines.push('- 유의: ' + w.message); });
    }

    if (m.planValidation && m.planValidation.creditValidation) {
      var cv = m.planValidation.creditValidation;
      lines.push('', '## 4. 6학기 수강계획 및 이수 기준 점검');
      lines.push('- 점검 상태: `' + cv.status + '` · 교과 총 ' + cv.totalSubjectCredits + '학점 · 국·수·영 합계 ' + cv.kmeCredits + '/' + cv.effectiveKmeCap + '학점');
    }

    if (m.remediation && m.remediation.items && m.remediation.items.length) {
      lines.push('', '## 5. 외부 보완 이수 경로');
      m.remediation.items.forEach(function (it) {
        lines.push('- **' + it.subjectName + '** (' + it.gapType + '): ' + it.availableModes.join(' / ') + ' — ' + it.gradingNotice.rankGrade);
      });
    }

    lines.push('', '## 6. 미확인 · 확인 불가 항목 (임의 가정 제외)');
    if (m.unverifiedItems && m.unverifiedItems.length) {
      m.unverifiedItems.forEach(function (u) { lines.push('- ' + u); });
    } else {
      lines.push('- 특이 미확인 항목 없음');
    }

    if (m.sources && m.sources.length) {
      lines.push('', '## 7. 근거 원문 출처');
      m.sources.forEach(function (s) {
        lines.push('- [' + s.kind + '] ' + s.title + (s.pageOrRow ? ' (' + s.pageOrRow.trim() + ')' : '') + (s.url ? ' — ' + s.url : ''));
      });
    }

    if (m.localMemo) {
      lines.push('', '## 8. 상담 메모 (로컬 전용 — 공유 링크 미포함)', m.localMemo);
    }

    var text = lines.join('\n');
    assertNoForbiddenTerms(text);
    return text;
  }

  function toPlainText(model) {
    var md = toMarkdown(model);
    return md
      .replace(/^#{1,6}\s*/gm, '')
      .replace(/\*\*/g, '')
      .replace(/`/g, '');
  }

  var FEAS_LABELS = {
    feasible: '동시 수강 가능',
    conditionally_feasible: '조건부 가능',
    infeasible: '수강 제약 충돌',
    indeterminate: '확인 불가(자료 보완 필요)',
    search_incomplete: '탐색 제한(범위 확인 필요)'
  };

  function toPrintableHtml(model) {
    var m = model || {};
    var parts = [
      '<article class="report-doc">',
      '<header class="report-head"><h1>' + escHtml(m.title) + '</h1>',
      '<p class="report-meta">' + escHtml(m.serviceVersion || 'V2.0 Beta') +
        ' (데이터 기준일 ' + escHtml(m.dataReferenceDate || '2026-12-06') + ')' +
        ' · 학교 편제: ' + escHtml(m.versions && m.versions.schoolCurriculumVersion) +
        ' · 대입 자료: ' + escHtml(m.versions && m.versions.universityAdmissionVersion) +
        ' · 정책 버전: ' + escHtml(m.versions && m.versions.policyVersion) + '</p>' +
        '<p class="report-beta-notice">' + escHtml(m.betaNotice || '') + '</p></header>',
      '<section><h2>1. 대상 고등학교</h2><p><strong>' + escHtml(m.school && m.school.name) + '</strong> (' +
        escHtml(m.school && (m.school.area + ' ' + m.school.district + ' · ' + m.school.kind)) +
        ') · 상태: ' + escHtml(m.school && m.school.dataStatus) + '</p>' +
        (m.neisSummary ? ('<p>NEIS 시간표 교차검증(기준일 ' + escHtml(m.neisSummary.referenceDate) + ' · 학교코드 <code>' + escHtml(m.neisSummary.atptCode + '/' + m.neisSummary.schoolCode) + '</code>): 입학년도·학기 개설확인 <strong>' + escHtml(m.neisSummary.exactMatchedCount) + '과목</strong> · 타 연도·학기 참고이력 ' + escHtml(m.neisSummary.referenceHistoryCount || 0) + '과목 · 시간표 단독 관측 ' + escHtml(m.neisSummary.neisOnlyCount) + '과목</p>') : '') +
        '</section>',
      '<section><h2>2. 모집단위별 편성 대조</h2>'
    ];
    (m.targets || []).forEach(function (t) {
      parts.push('<div class="report-unit"><h3>' + escHtml(t.uniName + ' ' + t.unitName) + '</h3>' +
        '<p>핵심 편성 확인(' + t.coreOffered.length + '/' + t.coreTotal + '): ' + escHtml(t.coreOffered.join(', ') || '없음') + '</p>' +
        '<p>핵심 미편성 확인: ' + escHtml(t.coreNotOffered.join(', ') || '없음') + '</p>' +
        '<p>교과 안내 과목 확인(' + t.recOffered.length + '/' + t.recTotal + '): ' + escHtml(t.recOffered.join(', ') || '없음') + '</p></div>');
    });
    parts.push('</section><section><h2>3. 미확인·확인 불가 항목</h2><ul>');
    (m.unverifiedItems && m.unverifiedItems.length ? m.unverifiedItems : ['특이 미확인 항목 없음']).forEach(function (u) {
      parts.push('<li>' + escHtml(u) + '</li>');
    });
    parts.push('</ul></section>');

    parts.push('<section><h2>4. 동시 수강 가능성 및 학점 점검</h2>');
    if (m.feasibility) {
      var fst = m.feasibility.feasibilityStatus || '';
      var fLabel = FEAS_LABELS[fst] || '상태 미확인';
      var conflicts = m.feasibility.conflicts || [];
      var indets = m.feasibility.indeterminateReasons || [];
      var warns = m.feasibility.warnings || [];
      parts.push('<p>판정 상태: <strong>' + escHtml(fLabel) + '</strong> (<code>' + escHtml(fst) + '</code>)' +
        ' · 충돌 ' + conflicts.length + '건 · 확인불가 ' + indets.length + '건 · 유의 ' + warns.length + '건</p>');
      if (conflicts.length) {
        parts.push('<ul>' + conflicts.map(function (c) { return '<li>충돌: ' + escHtml(c.message) + '</li>'; }).join('') + '</ul>');
      }
      if (indets.length) {
        parts.push('<ul>' + indets.map(function (r) { return '<li>확인불가: ' + escHtml(r.message) + '</li>'; }).join('') + '</ul>');
      }
      if (warns.length) {
        parts.push('<ul>' + warns.map(function (w) { return '<li>유의: ' + escHtml(w.message) + '</li>'; }).join('') + '</ul>');
      }
    } else {
      parts.push('<p>동시 수강 가능성 분석 대상 모집단위가 선택되지 않았습니다.</p>');
    }
    if (m.planValidation && m.planValidation.creditValidation) {
      var cv = m.planValidation.creditValidation;
      parts.push('<p>이수 기준 점검: <code>' + escHtml(cv.status) + '</code> · 교과 총 ' + escHtml(cv.totalSubjectCredits) + '학점 · 국·수·영 합계 ' + escHtml(cv.kmeCredits) + '/' + escHtml(cv.effectiveKmeCap) + '학점</p>');
    }
    parts.push('</section>');

    parts.push('<section><h2>5. 보완 경로 및 근거 원문 출처</h2>');
    if (m.remediation && m.remediation.items && m.remediation.items.length) {
      parts.push('<ul>' + m.remediation.items.map(function (it) {
        return '<li><strong>' + escHtml(it.subjectName) + '</strong> (' + escHtml(it.gapType) + '): ' + escHtml((it.availableModes || []).join(' / ')) + ' — ' + escHtml(it.gradingNotice && it.gradingNotice.rankGrade) + '</li>';
      }).join('') + '</ul>');
    } else {
      parts.push('<p>추가 외부 보완 이수 필요 항목 없음</p>');
    }
    if (m.sources && m.sources.length) {
      parts.push('<ul>' + m.sources.map(function (s) {
        return '<li>[' + escHtml(s.kind) + '] ' + escHtml(s.title) + (s.pageOrRow ? ' (' + escHtml(s.pageOrRow.trim()) + ')' : '') + (s.url ? ' — ' + escHtml(s.url) : '') + '</li>';
      }).join('') + '</ul>');
    }
    parts.push('</section>');

    if (m.localMemo) {
      parts.push('<section class="report-memo"><h2>상담 메모 (로컬 전용)</h2><p>' + escHtml(m.localMemo) + '</p></section>');
    }
    parts.push('</article>');
    var html = parts.join('\n');
    assertNoForbiddenTerms(html.replace(/<[^>]+>/g, ' '));
    return html;
  }

  var ReportEngine = {
    FORBIDDEN_TERMS: FORBIDDEN_TERMS.slice(),
    assertNoForbiddenTerms: assertNoForbiddenTerms,
    buildShareablePayload: buildShareablePayload,
    buildReportModel: buildReportModel,
    toMarkdown: toMarkdown,
    toPlainText: toPlainText,
    toPrintableHtml: toPrintableHtml
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = ReportEngine;
  } else {
    global.ReportEngine = ReportEngine;
  }
})(typeof window !== 'undefined' ? window : globalThis);
