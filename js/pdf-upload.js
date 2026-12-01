/* PDF.js 기반 로컬 PDF 파싱 — 파일은 브라우저 밖으로 나가지 않는다. */
(function (global) {
  'use strict';

  var PDFJS_SRC = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js';
  var PDFJS_WORKER = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js';
  var loading = null;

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
      s.onerror = function () { reject(new Error('PDF.js를 불러오지 못했습니다(네트워크 차단 가능)')); };
      document.head.appendChild(s);
    });
    return loading;
  }

  function readPdfText(file, onProgress) {
    return loadPdfJs().then(function (pdfjs) {
      return file.arrayBuffer().then(function (buf) {
        return pdfjs.getDocument({ data: buf }).promise;
      }).then(function (doc) {
        var pages = [];
        var chain = Promise.resolve();
        for (var i = 1; i <= doc.numPages; i++) {
          (function (n) {
            chain = chain.then(function () {
              return doc.getPage(n).then(function (page) {
                return page.getTextContent().then(function (tc) {
                  var txt = tc.items.map(function (it) { return it.str; }).join(' ');
                  pages.push({ page: n, text: txt });
                  if (onProgress) onProgress(n / doc.numPages);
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
    /* '편제' 또는 '기준 학점' 표가 있는 페이지를 우선 사용 */
    var hit = pages.filter(function (p) {
      var t = p.text.replace(/\s+/g, '');
      return t.indexOf('편제') !== -1 || t.indexOf('기준학점') !== -1;
    });
    return hit.length ? hit.slice(0, 12) : pages.slice(0, 20);
  }

  var Upload = {};

  Upload.open = function () {
    document.getElementById('uploadBackdrop').hidden = false;
    document.getElementById('uploadModal').hidden = false;
    document.getElementById('pdfResult').innerHTML = '';
    document.getElementById('pdfProgress').hidden = true;
  };

  Upload.close = function () {
    document.getElementById('uploadBackdrop').hidden = true;
    document.getElementById('uploadModal').hidden = true;
  };

  Upload.handleFile = function (file) {
    var out = document.getElementById('pdfResult');
    var bar = document.getElementById('pdfProgressBar');
    var prog = document.getElementById('pdfProgress');
    if (!file) return;
    if (file.size > 30 * 1024 * 1024) {
      out.innerHTML = '<div class="warn-box">30MB를 넘는 파일은 브라우저에서 처리하기 어렵습니다. 필요한 페이지만 잘라서 올려 주세요.</div>';
      return;
    }
    prog.hidden = false;
    bar.style.width = '4%';
    out.innerHTML = '<p class="muted">PDF를 읽는 중…</p>';

    readPdfText(file, function (p) { bar.style.width = Math.round(4 + p * 76) + '%'; })
      .then(function (res) {
        bar.style.width = '86%';
        var pages = pickPages(res.pages);
        var joined = pages.map(function (p) { return p.text; }).join('\n');
        if (joined.replace(/\s/g, '').length < 200) {
          out.innerHTML = '<div class="warn-box">텍스트를 거의 얻지 못했습니다. 스캔 이미지 PDF일 가능성이 있습니다(OCR 필요).</div>';
          prog.hidden = true;
          return;
        }
        var catalog = (global.Data.subjects && global.Data.subjects.subjects) || [];
        var found = global.Match.extractSubjectsFromText(joined, catalog);
        bar.style.width = '100%';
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
          subjects: found.map(function (f) { return { name: f.name, grades: f.grades, conditional: f.conditional }; })
        };
        school._subjKeys = {};
        school.subjects.forEach(function (x) {
          school._subjKeys[global.Match.keyOf(x.name)] = { name: x.name, grades: x.grades || [], conditional: !!x.conditional };
        });
        out.innerHTML =
          '<div class="info-box"><b>' + global.Util.esc(school.name) + '</b> — 과목명 ' + found.length + '개를 찾았습니다.</div>' +
          '<div style="max-height:180px;overflow:auto;font-size:11.8px;color:#374151;line-height:1.7">' +
            found.slice(0, 120).map(function (f) { return global.Util.esc(f.name); }).join(' · ') + '</div>' +
          '<div class="btn-row"><button class="btn btn-primary btn-sm" id="btnUsePdf" type="button">이 PDF로 매칭하기</button></div>';
        prog.hidden = true;
        var useBtn = document.getElementById('btnUsePdf');
        if (useBtn) {
          useBtn.onclick = function () {
            Upload.close();
            global.App.useUploadedSchool(school);
          };
        }
      })
      .catch(function (err) {
        out.innerHTML = '<div class="warn-box">PDF를 읽지 못했습니다: ' + global.Util.esc(err.message) + '</div>';
        prog.hidden = true;
      });
  };

  global.Upload = Upload;
})(window);
