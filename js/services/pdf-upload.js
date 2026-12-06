(function (global) {
  'use strict';

  /**
   * W4-01: 로컬 PDF 편제표 파서 + 세션 유지 서비스.
   * - 파일/텍스트는 브라우저 메모리 및 sessionStorage(pdf:...)에만 저장해 7개 페이지 이동 시 유지한다.
   * - 서버 전송 0건.
   */
  var PDFJS_SRC = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js';
  var PDFJS_WORKER = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js';
  var pdfLoader = null;

  function loadPdfJs() {
    if (global.pdfjsLib) return Promise.resolve(global.pdfjsLib);
    if (pdfLoader) return pdfLoader;
    pdfLoader = new Promise(function (resolve, reject) {
      var s = document.createElement('script');
      s.src = PDFJS_SRC;
      s.onload = function () {
        if (!global.pdfjsLib) return reject(new Error('pdf.js 초기화 실패'));
        global.pdfjsLib.GlobalWorkerOptions.workerSrc = PDFJS_WORKER;
        resolve(global.pdfjsLib);
      };
      s.onerror = function () { reject(new Error('pdf.js 로드 실패(오프라인 환경)')); };
      document.head.appendChild(s);
    });
    return pdfLoader;
  }

  function extractFromText(rawText, subjectsCatalog, fileName) {
    var text = String(rawText || '');
    var normalized = text.replace(/\s+/g, '');
    var catalog = (subjectsCatalog && subjectsCatalog.subjects) || [];
    var matched = [];
    var seen = {};
    var keyOf = global.MatchEngine ? global.MatchEngine.keyOf : function (s) { return String(s || '').replace(/\s+/g, ''); };

    catalog.forEach(function (entry) {
      var nm = entry.officialName || entry.name;
      if (!nm || nm.length < 2) return;
      var k = keyOf(nm);
      if (seen[k]) return;
      if (normalized.indexOf(k) !== -1 || text.indexOf(nm) !== -1) {
        seen[k] = true;
        matched.push({
          name: nm,
          gua: entry.subjectGroup || entry.gua || '기타',
          grades: [],
          terms: [],
          conditional: false,
          credit: entry.defaultCredits || null,
          creditConfirmed: false,
          defaultCreditHint: entry.defaultCredits || null,
          serviceSubjectId: entry.serviceSubjectId || null,
          pickLimit: null,
          provenance: { sourceFile: fileName || '로컬 업로드 PDF', extractionMethod: 'browser_local_pdf' }
        });
      }
    });

    var id = 'pdf:' + Date.now();
    return {
      id: id,
      name: (fileName ? fileName.replace(/\.pdf$/i, '') : '업로드 편제표') + ' (로컬 PDF)',
      area: '전국',
      district: '로컬 업로드',
      kind: '사용자 업로드',
      dataStatus: matched.length >= 20 ? 'verified' : 'partial',
      cohortYear: '2026',
      sourceFile: fileName || '로컬 PDF 텍스트',
      groupExtractionStatus: 'not_extracted',
      coverageScope: {
        cohortConfirmed: false,
        coveredGrades: [],
        coveredGroups: Array.from(new Set(matched.map(function (m) { return m.gua; }))),
        completeness: 'partial'
      },
      subjects: matched
    };
  }

  function processFile(file, subjectsMaster, onProgress) {
    return loadPdfJs().then(function (pdfjs) {
      return file.arrayBuffer().then(function (buf) {
        return pdfjs.getDocument({ data: buf }).promise;
      });
    }).then(function (doc) {
      var pages = doc.numPages || 0;
      var chunks = [];
      function next(p) {
        if (p > pages) return Promise.resolve(chunks.join('\n'));
        if (onProgress) onProgress(Math.round((p / pages) * 100), p, pages);
        return doc.getPage(p).then(function (page) {
          return page.getTextContent();
        }).then(function (tc) {
          chunks.push((tc.items || []).map(function (it) { return it.str; }).join(' '));
          return next(p + 1);
        });
      }
      return next(1);
    }).then(function (text) {
      var school = extractFromText(text, subjectsMaster, file.name);
      if (global.Store) global.Store.setPdfSchool(school);
      return school;
    });
  }

  function processRawText(text, title, subjectsMaster) {
    var school = extractFromText(text, subjectsMaster, title || '붙여넣은 편제표');
    if (global.Store) global.Store.setPdfSchool(school);
    return school;
  }

  global.PdfUploadService = {
    extractFromText: extractFromText,
    processFile: processFile,
    processRawText: processRawText
  };
})(window);
