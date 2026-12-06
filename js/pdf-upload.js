/* U6 — PDF 로컬 업로드 (드래그앤드롭 + 5단계 진행 피드백)
 *
 *  ① 파일 읽기 → ② 텍스트 추출 → ③ 과목 매칭 → ④ 적용 → ⑤ 완료/실패 안내
 *  - 파일은 브라우저 메모리에서만 읽고 어디에도 저장·전송하지 않는다.
 *  - 큰 문서에서 멈춘 것처럼 보이지 않도록 페이지 진행률(N/M)과 인식 과목 수를 실시간으로 보여 준다.
 *  - 취소하면 즉시 중단하고 메모리를 해제한다.
 */
(function (global) {
  'use strict';

  var PDFJS_SRC = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js';
  var PDFJS_WORKER = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js';
  var MAX_BYTES = 30 * 1024 * 1024;
  var loading = null;

  var Upload = {
    state: 'idle',     /* idle | over | running | ready | done | fail */
    stage: 0,          /* 0(대기) ~ 5 */
    canceled: false,
    doc: null,
    school: null,
    fileName: ''
  };

  function byId(id) { return document.getElementById(id); }

  function loadPdfJs() {
    if (global.pdfjsLib) return Promise.resolve(global.pdfjsLib);
    if (loading) return loading;
    loading = new Promise(function (resolve, reject) {
      var s = document.createElement('script');
      s.src = PDFJS_SRC;
      s.onload = function () {
        if (!global.pdfjsLib) return reject(new Error('pdf.js 초기화 실패'));
        global.pdfjsLib.GlobalWorkerOptions.workerSrc = PDFJS_WORKER;
        resolve(global.pdfjsLib);
      };
      s.onerror = function () { reject({ code: 'lib' }); };
      document.head.appendChild(s);
    });
    return loading;
  }

  /* ---------- 화면 ---------- */
  var STAGES = ['파일 읽기', '텍스트 추출', '과목 매칭', '적용', '완료'];

  function renderStages() {
    var ol = byId('pdfSteps');
    if (!ol) return;
    var html = STAGES.map(function (label, i) {
      var n = i + 1;
      var cls;
      if (Upload.state === 'fail' && n === 5) cls = 'is-fail';
      else if (Upload.stage > n) cls = 'is-done';
      else if (Upload.stage === n) cls = (Upload.state === 'ready' ? 'is-ready' : 'is-on');
      else cls = '';
      var mark = Upload.stage > n ? '✓' : String(n);
      return '<li class="' + cls + '"><b>' + mark + '</b>' + label + '</li>';
    }).join('');
    ol.innerHTML = html;
  }

  function setStage(n, state, meta) {
    Upload.stage = n;
    if (state) Upload.state = state;
    renderStages();
    var flow = byId('pdfFlow');
    if (flow) flow.hidden = Upload.stage === 0;
    var m = byId('pdfMeta');
    if (m && meta != null) m.textContent = meta;
    var cancel = byId('btnPdfCancel');
    if (cancel) cancel.hidden = !(Upload.state === 'running');
    var drop = byId('dropZone');
    if (drop) drop.classList.toggle('is-busy', Upload.state === 'running');
  }

  function setProgress(pct, label) {
    var bar = byId('pdfProgressBar');
    if (bar) bar.style.width = Math.max(0, Math.min(100, pct)) + '%';
    if (label) {
      var m = byId('pdfMeta');
      if (m) m.textContent = label;
    }
  }

  function reset() {
    Upload.state = 'idle';
    Upload.stage = 0;
    Upload.canceled = false;
    Upload.school = null;
    Upload.doc = null;
    Upload.fileName = '';
    renderStages();
    setProgress(0);
    var flow = byId('pdfFlow');
    if (flow) flow.hidden = true;
    var drop = byId('dropZone');
    if (drop) drop.classList.remove('is-busy', 'is-over');
  }

  function fail(reason, detail) {
    Upload.state = 'fail';
    setStage(5, 'fail', '중단');
    var out = byId('pdfResult');
    var alt = '<div class="ri-act"><a class="btn btn-line btn-sm" href="https://www.schoolinfo.go.kr" target="_blank" rel="noopener noreferrer">학교알리미에서 원문 열기 ↗</a>' +
      '<a class="btn btn-ghost btn-sm" href="https://search.naver.com/search.naver?query=' +
      encodeURIComponent((Upload.fileName || '학교') + ' 학교교육과정 편성 운영 계획 PDF') +
      '" target="_blank" rel="noopener noreferrer">검색으로 찾기 ↗</a></div>';
    out.innerHTML = '<div class="warn-box"><b>PDF를 처리하지 못했습니다 — ' + global.Util.esc(reason) + '</b>' +
      (detail ? '<br>' + global.Util.esc(detail) : '') + '</div>' + alt;
    Upload.canceled = false;
  }

  /* ---------- 처리 ---------- */
  function readPdfText(file) {
    return loadPdfJs().then(function (pdfjs) {
      return file.arrayBuffer().then(function (buf) {
        return pdfjs.getDocument({ data: buf }).promise;
      }).then(function (doc) {
        Upload.doc = doc;
        var pages = [];
        var chain = Promise.resolve();
        for (var i = 1; i <= doc.numPages; i++) {
          (function (n) {
            chain = chain.then(function () {
              if (Upload.canceled) return Promise.reject({ canceled: true });
              return doc.getPage(n).then(function (page) {
                return page.getTextContent().then(function (tc) {
                  if (Upload.canceled) return Promise.reject({ canceled: true });
                  var txt = tc.items.map(function (it) { return it.str; }).join(' ');
                  pages.push({ page: n, text: txt });
                  setProgress(30 + (n / doc.numPages) * 55,
                    '텍스트 추출 ' + n + '/' + doc.numPages + '쪽 · 인식 글자 ' +
                    pages.reduce(function (a, p) { return a + p.text.replace(/\s/g, '').length; }, 0).toLocaleString('ko-KR') + '자');
                });
              });
            });
          })(i);
        }
        return chain.then(function () { return { pages: pages, numPages: doc.numPages }; });
      });
    });
  }

  function pickPages(pages) {
    var hit = pages.filter(function (p) {
      var t = p.text.replace(/\s+/g, '');
      return t.indexOf('편제') !== -1 || t.indexOf('기준학점') !== -1 || t.indexOf('학점배당') !== -1;
    });
    return hit.length ? hit.slice(0, 12) : pages.slice(0, 20);
  }

  Upload.handleFile = function (file) {
    if (!file) return;
    reset();
    Upload.fileName = file.name || '';
    var out = byId('pdfResult');
    out.innerHTML = '';

    /* ⓪ 입력 확인 */
    if (!/\.pdf$/i.test(file.name || '') && file.type !== 'application/pdf') {
      fail('형식 오류', 'PDF 파일만 읽을 수 있습니다. 학교알리미에서 받은 PDF를 선택해 주세요.');
      return;
    }
    if (file.size > MAX_BYTES) {
      fail('파일 크기 초과', '30MB를 넘는 파일은 브라우저에서 처리하기 어렵습니다. 필요한 페이지만 잘라서 올려 주세요.');
      return;
    }

    setStage(1, 'running', '파일 읽기 — ' + Math.round(file.size / 1024) + 'KB');
    setProgress(4);
    Upload.canceled = false;

    readPdfText(file).then(function (res) {
      if (Upload.canceled) return;
      setStage(2, 'running', '텍스트 추출 완료 — ' + res.numPages + '쪽');
      setProgress(86);
      var pages = pickPages(res.pages);
      var joined = pages.map(function (p) { return p.text; }).join('\n');
      var letters = joined.replace(/\s/g, '').length;

      setStage(3, 'running', '과목 매칭 중…');
      var catalog = (global.Data.subjects && global.Data.subjects.subjects) || [];
      var found = global.Match.extractSubjectsFromText(joined, catalog);

      if (letters < 200 || !found.length) {
        Upload.state = 'fail';
        setStage(5, 'fail', '텍스트를 얻지 못했습니다');
        out.innerHTML = '<div class="warn-box"><b>스캔 이미지 PDF로 보입니다.</b> ' +
          '이 문서에서는 텍스트를 거의 얻지 못했습니다(' + letters.toLocaleString('ko-KR') + '자, 과목 ' + found.length + '개). ' +
          '이미지로 된 편제표는 브라우저에서 바로 읽을 수 없어 OCR이 필요합니다.</div>' +
          '<div class="ri-act"><a class="btn btn-line btn-sm" href="https://www.schoolinfo.go.kr" target="_blank" rel="noopener noreferrer">학교알리미에서 원문 열기 ↗</a></div>';
        return;
      }

      setProgress(100, '과목 ' + found.length + '개 확인 — 적용 대기');
      var school = {
        id: 'pdf:' + file.name,
        name: file.name.replace(/\.pdf$/i, ''),
        area: 'PDF',
        district: '업로드',
        kind: 'PDF',
        subkind: '브라우저에서 읽은 PDF',
        address: res.numPages + '쪽 중 ' + pages.length + '쪽에서 추출',
        dataStatus: found.length >= 10 ? 'partial' : 'needs_manual',
        reason: '업로드한 PDF에서 추출한 과목 목록입니다(학년·학기 귀속은 확인하지 않음).',
        students: {},
        subjects: found.map(function (f) { return { name: f.name, grades: f.grades, terms: [], conditional: f.conditional }; })
      };
      school._subjKeys = {};
      school.subjects.forEach(function (x) {
        school._subjKeys[global.Match.keyOf(x.name)] = { name: x.name, grades: x.grades || [], conditional: !!x.conditional };
      });
      Upload.school = school;

      var partial = found.length < 10;
      out.innerHTML =
        '<div class="info-box"><b>' + global.Util.esc(school.name) + '</b> — ' + res.numPages + '쪽 중 ' + pages.length +
          '쪽에서 과목명 <b>' + found.length + '개</b>를 확인했습니다.' +
          (partial ? '<br><b>부분 성공</b> — 과목 수가 적습니다. 표 일부만 인식되었을 수 있습니다.' : '') + '</div>' +
        '<div class="pdf-found">' + found.slice(0, 120).map(function (f) { return global.Util.esc(f.name); }).join(' · ') + '</div>' +
        '<div class="btn-row"><button class="btn btn-primary btn-sm" id="btnUsePdf" type="button">이 PDF로 매칭하기 (적용)</button>' +
        '<button class="btn btn-line btn-sm" id="btnPdfRetry" type="button">다른 파일 선택</button></div>';

      setStage(4, 'ready', '적용 대기 — 과목 ' + found.length + '개');

      var useBtn = byId('btnUsePdf');
      if (useBtn) {
        useBtn.onclick = function () {
          if (!Upload.school) return;
          setStage(5, 'done', '완료 — 매칭 화면으로 이동');
          var sch = Upload.school;
          setTimeout(function () {
            Upload.close();
            global.App.useUploadedSchool(sch);
          }, 220);
        };
      }
      var retry = byId('btnPdfRetry');
      if (retry) retry.onclick = function () { reset(); var i = byId('fileInput'); if (i) i.click(); };
    }).catch(function (err) {
      if (err && err.canceled) return;
      if (Upload.canceled) return;
      var msg = err && (err.message || '');
      if (err && err.code === 'lib') {
        fail('PDF.js를 불러오지 못했습니다', '네트워크에서 라이브러리를 받지 못했습니다(차단 가능). 인터넷 연결을 확인하거나 학교알리미 원문을 이용하세요.');
      } else if (/password/i.test(msg) || (err && err.name === 'PasswordException')) {
        fail('암호가 걸린 PDF', '비밀번호를 풀 수 있는 PDF로 다시 저장한 뒤 시도해 주세요.');
      } else if (/invalid/i.test(msg) || (err && err.name === 'InvalidPDFException')) {
        fail('형식 오류', '손상되었거나 PDF가 아닌 파일입니다.');
      } else {
        fail('읽지 못했습니다', msg || '알 수 없는 오류');
      }
    });
  };

  Upload.cancel = function () {
    if (Upload.state !== 'running') return;
    Upload.canceled = true;
    Upload.state = 'idle';
    if (Upload.doc) {
      try { Upload.doc.destroy(); } catch (e) { /* 무시 */ }
      Upload.doc = null;
    }
    setStage(0, 'idle', '취소했습니다.');
    setProgress(0);
    var out = byId('pdfResult');
    if (out) out.innerHTML = '<p class="hint">처리를 취소했습니다. 다시 시도하려면 파일을 선택하세요.</p>';
  };

  Upload.open = function () {
    byId('uploadBackdrop').hidden = false;
    byId('uploadModal').hidden = false;
    reset();
    byId('pdfResult').innerHTML = '';
  };

  Upload.close = function () {
    if (Upload.state === 'running') Upload.cancel();
    byId('uploadBackdrop').hidden = true;
    byId('uploadModal').hidden = true;
  };

  /* 테스트용: 상태를 직접 지정 */
  Upload._setState = function (stage, state, meta) { setStage(stage, state, meta); };

  global.Upload = Upload;
})(window);
