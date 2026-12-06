#!/usr/bin/env python3
"""표(편제표) 구조 추출 도구 — PDF 텍스트 좌표 또는 스캔 PDF의 OCR 좌표에서 열·행을 복원한다.

- `page_tokens()`: 페이지마다 단어/문자 상자 목록. 텍스트 층이 없으면 RapidOCR(한국어 인식 모델)로 읽는다.
- `find_curriculum_tables()`: '학년/학기' 머리글을 가진 편제표를 찾아 열 구간을 정하고,
  행마다 (교과, 유형, 과목명, 학기별 학점 6칸)을 채운다.
- OCR 결과는 `build/ocr_cache/<파일해시>.json` 에 남겨 재실행을 빠르게 한다.
"""
import hashlib, json, os, re, sys
import pymupdf

pymupdf.TOOLS.mupdf_display_errors(False)

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
CACHE = os.path.join(BASE, 'build', 'ocr_cache')
# OCR 모델 경로는 환경변수로 바꿀 수 있다(모델 파일은 저장소에 넣지 않는다).
_DEFAULT_OCR = '/workspace/tools/ocr'
OCR_MODEL = os.environ.get('OCR_MODEL', os.path.join(_DEFAULT_OCR, 'korean_rec.onnx'))
OCR_DICT = os.environ.get('OCR_DICT', os.path.join(_DEFAULT_OCR, 'korean_dict.txt'))

_engine = None
WIN_OCR_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'win_ocr.ps1')


def _win_ocr_available():
    """Windows 전용 native WinRT OCR은 win32 플랫폼에서만 활성화한다."""
    return sys.platform == 'win32' and os.path.exists(WIN_OCR_SCRIPT)


def _has_korean_onnx():
    return os.path.exists(OCR_MODEL) and os.path.exists(OCR_DICT)


def engine():
    global _engine
    if _engine is None:
        from rapidocr_onnxruntime import RapidOCR
        if _has_korean_onnx():
            _engine = RapidOCR(rec_model_path=OCR_MODEL, rec_keys_path=OCR_DICT,
                               det_limit_side_len=1280, det_limit_type='max')
        else:
            _engine = RapidOCR()
    return _engine


def _win_ocr_files(paths):
    """Run Windows native Korean OCR (win_ocr.ps1) over a batch of PNG paths."""
    import subprocess
    if not paths or not _win_ocr_available():
        return {}
    cmd = ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', WIN_OCR_SCRIPT] + list(paths)
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=180)
        raw = r.stdout.decode('utf-8', 'replace').strip()
        if not raw:
            return {}
        data = json.loads(raw)
        if isinstance(data, dict):
            data = [data]
        return {item['path']: item.get('tokens') or [] for item in data if isinstance(item, dict) and 'path' in item}
    except Exception:
        return {}


def _ocr_tokens(pix):
    import numpy as np
    if not _has_korean_onnx() and _win_ocr_available():
        import tempfile
        from PIL import Image
        os.makedirs(CACHE, exist_ok=True)
        with tempfile.NamedTemporaryFile(suffix='.png', dir=CACHE, delete=False) as tf:
            tmp_png = tf.name
        try:
            if hasattr(pix, 'save'):
                pix.save(tmp_png)
            else:
                Image.fromarray(np.array(pix.convert('RGB'))).save(tmp_png)
            res = _win_ocr_files([tmp_png])
            toks = res.get(tmp_png) or next(iter(res.values()), [])
            if toks:
                return toks
        finally:
            try:
                os.remove(tmp_png)
            except OSError:
                pass
    if hasattr(pix, 'samples'):
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
        if pix.n == 4:
            img = img[:, :, :3]
    else:  # PIL.Image
        img = np.array(pix.convert('RGB'))
    res, _ = engine()(img)
    out = []
    for box, txt, sc in (res or []):
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        out.append([min(xs), min(ys), max(xs), max(ys), txt.strip(), round(float(sc), 2)])
    return out


def table_like_pages(doc, min_lines=4, max_scan=160):
    """스캔 PDF에서 표가 있는 쪽을 OCR 없이 골라낸다.
    표는 가로 괘선이 여러 줄 있어서, 저해상도(72dpi) 회색조에서 화면 폭의 절반 이상을
    차지하는 어두운 가로줄을 세는 것만으로 후보를 추린다(쪽당 수십 ms).
    """
    import numpy as np
    cands = []
    for i, pg in enumerate(doc):
        if i >= max_scan:
            break
        try:
            pix = pg.get_pixmap(dpi=72, colorspace=pymupdf.csGRAY)
            a = np.frombuffer(pix.samples, dtype=np.uint8)
            if pix.height <= 0 or pix.width <= 0:
                continue
            a = a[:pix.height * pix.width].reshape(pix.height, pix.width)
            dark = a < 140
            lines = int((dark.sum(axis=1) > pix.width * 0.5).sum())
            if lines >= min_lines:
                cands.append(i)
        except Exception:
            continue
    return cands


def _is_mojibake_text(text):
    """Detect broken PDF font/CMap encodings (high CJK/PUA/Jamo/replacement ratio vs Hangul syllables)."""
    if not text or len(text.strip()) < 20:
        return False
    hangul = len(re.findall(r'[\uAC00-\uD7A3]', text))
    weird = len(re.findall(r'[\u1100-\u11FF\u1C00-\u1CFF\u2E80-\u2FDF\u3400-\u9FFF\uA000-\uABFF\uD7B0-\uF8FF\uFFFD]', text))
    if weird >= 15 and weird > hangul * 0.4:
        return True
    if len(text.strip()) >= 80 and hangul < 5:
        return True
    return False


def page_tokens(path, dpi=300, use_cache=True, max_pages=None):
    """[{page, tokens:[[x0,y0,x1,y1,text,score]], source, alt}] — alt는 OCR 보조 좌표(텍스트+이미지 혼합 페이지)"""
    key = hashlib.sha1((os.path.abspath(path) + f'|{dpi}|v9').encode()).hexdigest()[:16]
    cp = os.path.join(CACHE, key + '.json')
    if use_cache and os.path.exists(cp):
        try:
            return json.load(open(cp))
        except Exception:
            os.remove(cp)
    doc = pymupdf.open(path)
    pages = []
    # 25쪽 초과 스캔·혼합 문서를 포함해 충분한 OCR 예산을 확보하고, 앞쪽 목차 대신 편제표 키워드 인접 페이지를 우선 OCR 한다.
    ocr_budget = 24 if len(doc) > 80 else 28
    try:
        table_pages = set(table_like_pages(doc, max_scan=160))
    except Exception:
        table_pages = set()
    raw_texts = []
    for pg in doc:
        tx = pg.get_text() or ''
        raw_texts.append('' if _is_mojibake_text(tx) else tx)
    scan_mode = not any(len(tx.strip()) > 40 for tx in raw_texts)
    curr_anchor_pages = {
        i for i, tx in enumerate(raw_texts)
        if any(kw in tx for kw in ('편제', '편성표', '학점 배당', '학점배당', '공통국어', '학교지정', '선택과목'))
    }
    def _ocr_priority(pi, chars, imgs):
        near_anchor = any(abs(pi - ap) <= 6 for ap in curr_anchor_pages)
        in_tbl = pi in table_pages
        if near_anchor and (in_tbl or imgs > 0):
            return 0
        if in_tbl:
            return 1
        if imgs > 0 and pi >= 3:
            return 2
        return 3
    # OCR 후보 페이지 우선순위 선별
    ocr_cands = []
    for i, pg in enumerate(doc):
        if max_pages and i >= max_pages:
            break
        text = raw_texts[i]
        chars = len(text.strip())
        imgs = len(pg.get_images())
        need = chars < 60 or (imgs > 0 and chars < 600)
        if need and scan_mode and table_pages and not any((i + d) in table_pages for d in (-1, 0, 1)):
            need = False
        if need and table_pages and not scan_mode and len(table_pages) >= 3 and i not in table_pages and not imgs:
            need = False
        if need:
            ocr_cands.append((_ocr_priority(i, chars, imgs), i))
    ocr_cands.sort()
    allowed_ocr = {i for _, i in ocr_cands[:ocr_budget]}

    pending_ocr = []
    for i, pg in enumerate(doc):
        if max_pages and i >= max_pages:
            break
        text = raw_texts[i]
        if not text:
            chars = 0
            text_toks = []
        else:
            chars = len(text.strip())
            words = pg.get_text('words')
            text_toks = []
            for w in (words or []):
                wt = w[4].strip()
                if not wt:
                    continue
                sems_cat = re.findall(r'[1-3]?\s*학기', wt)
                if len(sems_cat) >= 2 and ''.join(sems_cat).replace(' ', '') == wt.replace(' ', ''):
                    dx = (w[2] - w[0]) / len(sems_cat)
                    for si, stxt in enumerate(sems_cat):
                        text_toks.append([w[0] + si * dx + 0.8, w[1], w[0] + (si + 1) * dx - 0.8, w[3], stxt.strip(), 1.0])
                else:
                    text_toks.append([w[0], w[1], w[2], w[3], wt, 1.0])
        imgs = len(pg.get_images())
        if i not in allowed_ocr:
            pages.append({'page': i + 1, 'tokens': text_toks, 'source': 'text'})
            continue
        pix = pg.get_pixmap(dpi=dpi)
        if not _has_korean_onnx() and _win_ocr_available():
            import tempfile
            os.makedirs(CACHE, exist_ok=True)
            with tempfile.NamedTemporaryFile(suffix='.png', dir=CACHE, delete=False) as tf:
                tmp_png = tf.name
            pix.save(tmp_png)
            idx_page = len(pages)
            pages.append({'page': i + 1, 'tokens': [], 'source': 'ocr' if chars < 40 else 'ocr+text',
                          'alt': text_toks or None, 'width': pix.width, 'height': pix.height})
            pending_ocr.append((idx_page, tmp_png))
        else:
            ocr_toks = _ocr_tokens(pix)
            pages.append({'page': i + 1, 'tokens': ocr_toks, 'source': 'ocr' if chars < 40 else 'ocr+text',
                          'alt': text_toks or None, 'width': pix.width, 'height': pix.height})
    if pending_ocr:
        try:
            batch_res = _win_ocr_files([p for _, p in pending_ocr])
            for idx_page, png_p in pending_ocr:
                pages[idx_page]['tokens'] = batch_res.get(png_p) or []
        finally:
            for _, png_p in pending_ocr:
                try:
                    os.remove(png_p)
                except OSError:
                    pass
    os.makedirs(CACHE, exist_ok=True)
    tmp = cp + '.tmp'
    json.dump(pages, open(tmp, 'w'), ensure_ascii=False)
    try:
        doc.close()
    except Exception:
        pass
    os.replace(tmp, cp)
    return pages



# ---------- HWP 안에 들어 있는 스캔 이미지 ----------
def hwp_image_pages(path, scale=1.6, cache=True):
    """HWP5 문서의 BinData 이미지를 페이지처럼 읽어 OCR 좌표를 돌려준다(스캔 편제표 대응)."""
    import hashlib, io, tempfile
    import olefile
    from PIL import Image
    key = hashlib.sha1((os.path.abspath(path) + f'|img{scale}|v2').encode()).hexdigest()[:16]
    cp = os.path.join(CACHE, key + '.json')
    if cache and os.path.exists(cp):
        try:
            return json.load(open(cp))
        except Exception:
            os.remove(cp)
    ole = olefile.OleFileIO(path)
    cands = []
    for entry in ole.listdir():
        if entry[0] != 'BinData' or len(entry) != 2:
            continue
        try:
            data = ole.openstream(entry).read()
            img = Image.open(io.BytesIO(data)).convert('RGB')
        except Exception:
            continue
        w, h = img.size
        if w < 400 or h < 400:
            continue
        cands.append((w * h, entry[1], img))
    ole.close()
    cands.sort(key=lambda x: x[0], reverse=True)
    pages = []
    if cands and not _has_korean_onnx() and _win_ocr_available():
        os.makedirs(CACHE, exist_ok=True)
        tmp_items = []
        try:
            for idx_n, (_area, nm, img) in enumerate(cands[:16], 1):
                w, h = img.size
                if scale != 1:
                    img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
                with tempfile.NamedTemporaryFile(suffix='.png', dir=CACHE, delete=False) as tf:
                    img.save(tf.name)
                    tmp_items.append((idx_n, nm, img.size[0], img.size[1], tf.name))
            batch_res = _win_ocr_files([it[4] for it in tmp_items])
            for idx_n, nm, iw, ih, tp in tmp_items:
                toks = batch_res.get(tp) or []
                pages.append({'page': idx_n, 'tokens': toks, 'source': 'hwp-image', 'name': nm,
                              'width': iw, 'height': ih})
        finally:
            for _, _, _, _, tp in tmp_items:
                try:
                    os.remove(tp)
                except OSError:
                    pass
    else:
        for idx_n, (_area, nm, img) in enumerate(cands[:16], 1):
            w, h = img.size
            if scale != 1:
                img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
            toks = _ocr_tokens(img)
            pages.append({'page': idx_n, 'tokens': toks, 'source': 'hwp-image', 'name': nm,
                          'width': img.size[0], 'height': img.size[1]})
    os.makedirs(CACHE, exist_ok=True)
    tmp = cp + '.tmp'
    json.dump(pages, open(tmp, 'w'), ensure_ascii=False)
    os.replace(tmp, cp)
    return pages


def hwpx_image_pages(path, scale=1.4, cache=True):
    """HWPX 문서에 삽입된 그림(BinData/*.png·jpg)을 페이지처럼 읽어 OCR 좌표를 돌려준다.
    편제표를 그림으로 붙여 넣은 학교(경인고 등)에서 표 구조를 되살리기 위한 경로다.
    EMF/WMF 는 래스터화 도구가 없어 건너뛴다."""
    import zipfile, io, tempfile
    from PIL import Image
    key = hashlib.sha1((os.path.abspath(path) + f'|himg{scale}|v2').encode()).hexdigest()[:16]
    cp = os.path.join(CACHE, key + '.json')
    if cache and os.path.exists(cp):
        try:
            return json.load(open(cp))
        except Exception:
            os.remove(cp)
    pages = []
    try:
        z = zipfile.ZipFile(path)
    except Exception:
        return pages
    names = [n for n in z.namelist()
             if re.search(r'\.(png|jpe?g|bmp|gif)$', n, re.I) and 'Preview' not in n]
    cands = []
    for nm in names:
        try:
            img = Image.open(io.BytesIO(z.read(nm))).convert('RGB')
        except Exception:
            continue
        w, h = img.size
        if w < 500 or h < 400 or w * h < 400000:
            continue
        cands.append((w * h, nm, img))
    cands.sort(key=lambda x: x[0], reverse=True)
    if cands and not _has_korean_onnx() and _win_ocr_available():
        os.makedirs(CACHE, exist_ok=True)
        tmp_items = []
        try:
            for idx_n, (_area, nm, img) in enumerate(cands[:16], 1):
                w, h = img.size
                if scale != 1:
                    img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
                with tempfile.NamedTemporaryFile(suffix='.png', dir=CACHE, delete=False) as tf:
                    img.save(tf.name)
                    tmp_items.append((idx_n, nm, img.size[0], img.size[1], tf.name))
            batch_res = _win_ocr_files([it[4] for it in tmp_items])
            for idx_n, nm, iw, ih, tp in tmp_items:
                toks = batch_res.get(tp) or []
                if len(toks) >= 10:
                    pages.append({'page': len(pages) + 1, 'tokens': toks, 'source': 'hwpx-image', 'name': nm,
                                  'width': iw, 'height': ih})
        finally:
            for _, _, _, _, tp in tmp_items:
                try:
                    os.remove(tp)
                except OSError:
                    pass
    else:
        for _area, nm, img in cands[:16]:
            w, h = img.size
            if scale != 1:
                img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
            toks = _ocr_tokens(img)
            if len(toks) < 10:
                continue
            pages.append({'page': len(pages) + 1, 'tokens': toks, 'source': 'hwpx-image', 'name': nm,
                          'width': img.size[0], 'height': img.size[1]})
    os.makedirs(CACHE, exist_ok=True)
    tmp = cp + '.tmp'
    json.dump(pages, open(tmp, 'w'), ensure_ascii=False)
    os.replace(tmp, cp)
    return pages


def headerless_rows(pages):
    """머리글을 못 찾은 스캔 표에서 '과목 + 숫자 두 개(기준·운영 학점)' 행만으로 과목명을 모은다.
    학기 열 구조는 알 수 없으므로 sems는 비운다(귀속 미확인으로 남긴다)."""
    rows_out = []
    for p in pages:
        rows = _rows(p['tokens'])
        for row in rows:
            cells = _join_cells(row)
            if len(cells) < 3:
                continue
            nums = [i for i, c in enumerate(cells) if re.fullmatch(r'\d+(\.\d+)?', c['text'])]
            if len(nums) < 2:
                continue
            first = nums[0]
            subj = ''
            for j in range(first - 1, -1, -1):
                t = cells[j]['text']
                if re.fullmatch(r'[\d\s.~\-]+', t):
                    continue
                if len(t) < 2:
                    continue
                subj = t
                break
            if not subj:
                continue
            left = [c['text'] for c in cells[:first - 1] if c['text'] and not re.fullmatch(r'[\d\s.~\-]+', c['text'])]
            gua = left[0] if len(left) >= 2 else ''
            typ = left[1] if len(left) >= 3 else (left[0] if len(left) == 1 else '')
            rows_out.append({'subject': subj, 'type': typ, 'gua': gua, 'sems': [None] * 6,
                             'conditional': False})
    return rows_out


def grid_from_tokens(tokens, tol=None):
    """OCR/PDF 좌표 → 격자. 열 위치를 모아 열 경계를 정하고, 행마다 셀을 열에 넣는다.
    스캔 표에서도 `curriculum.parse_curriculum` 을 그대로 쓸 수 있게 한다."""
    rows = _rows(tokens)
    if len(rows) < 5:
        return None
    cells = [_join_cells(r, gap_ratio=1.1) for r in rows]
    if tol is None:
        # 학기('1학기', '2학기') 등 인접 열 간격이 좁은 PDF에 맞춰 동적 tol 계산
        sem_xs = sorted(
            (c['x0'] + c['x1']) / 2
            for cs in cells[:15]
            for c in cs
            if re.fullmatch(r'(?:[1-3]?\s*학기|[1-3]\s*[-~]\s*[12])', c['text'].replace(' ', ''))
        )
        diffs = [sem_xs[i + 1] - sem_xs[i] for i in range(len(sem_xs) - 1) if sem_xs[i + 1] - sem_xs[i] >= 8.0]
        tol = min(20.0, max(7.0, min(diffs) * 0.45)) if diffs else 16.0
    centers = []
    for cs in cells:
        if len(cs) >= 3:
            centers += [(c['x0'] + c['x1']) / 2 for c in cs]
    if len(centers) < 6:
        return None
    centers.sort()
    clusters = [[centers[0]]]
    for x in centers[1:]:
        if x - clusters[-1][-1] <= tol:
            clusters[-1].append(x)
        else:
            clusters.append([x])
    colx = [sum(c) / len(c) for c in clusters]
    if len(colx) > 36:
        return None
    grid = []
    for cs in cells:
        row = [''] * len(colx)
        for c in cs:
            xc = (c['x0'] + c['x1']) / 2
            k = min(range(len(colx)), key=lambda i: abs(colx[i] - xc))
            if abs(colx[k] - xc) > tol * 1.8:
                continue
            row[k] = (row[k] + ' ' + c['text']).strip() if row[k] else c['text']
        grid.append(row)
    return grid


def ocr_pages_to_tables(pages, verbose=False):
    """OCR 좌표 페이지 목록에서 편제표를 뽑는다(page_tokens 결과와 같은 형태)."""
    tables = []
    prev_text = ''
    for p in pages:
        for tokens, src in ((p['tokens'], p.get('source', 'ocr')), (p.get('alt'), 'text')):
            if not tokens:
                continue
            rows = _rows(tokens)
            cols = _header_info(rows)
            if not cols:
                continue
            out_rows = _table_rows(rows[cols['row_index'] + 1:], cols)
            if len(out_rows) < 5:
                continue
            title = _title_of(rows, cols['row_index'])
            page_text = ' '.join(t[4] for t in p['tokens'])
            m = (re.search(r'(20\d\d)\s*학년도?\s*(?:입학|신입생)', title)
                 or re.search(r'(20\d\d)\s*학년도?\s*(?:입학|신입생)', page_text)
                 or re.search(r'(20\d\d)\s*학년도?\s*(?:입학|신입생)', prev_text[-800:]))
            tables.append({'page': p['page'], 'source': src, 'cohort': m.group(1) if m else None,
                           'title': title[-120:], 'rows': out_rows})
            if verbose:
                print(f"page {p['page']} ({src}) rows={len(out_rows)}")
            break
        prev_text = ' '.join(t[4] for t in (p.get('tokens') or []))
    return tables


# ---------- 행/열 복원 ----------
def _rows(tokens, gap=None):
    """y 중심으로 묶어 행 목록으로"""
    if not tokens:
        return []
    items = sorted(tokens, key=lambda t: (t[1] + t[3]) / 2)
    heights = [t[3] - t[1] for t in items if t[3] > t[1]]
    h = sorted(heights)[len(heights) // 2] if heights else 12
    tol = gap if gap else max(6, h * 0.6)
    rows, cur, cy = [], [], None
    for t in items:
        yc = (t[1] + t[3]) / 2
        if cy is None or abs(yc - cy) <= tol:
            cur.append(t)
            cy = yc if cy is None else (cy * (len(cur) - 1) + yc) / len(cur)
        else:
            rows.append(sorted(cur, key=lambda x: x[0]))
            cur, cy = [t], yc
    if cur:
        rows.append(sorted(cur, key=lambda x: x[0]))
    return rows


def _center(t):
    return (t[0] + t[2]) / 2


def _join_cells(tokens, gap_ratio=1.6):
    """한 행의 토큰을 x 간격으로 셀 단위로 묶는다"""
    if not tokens:
        return []
    heights = [t[3] - t[1] for t in tokens]
    h = sorted(heights)[len(heights) // 2] if heights else 12
    cells, cur = [], [tokens[0]]
    for t in tokens[1:]:
        prev = cur[-1]
        if ('학기' in prev[4] and '학기' in t[4]) or (t[0] - prev[2] > max(6, h * gap_ratio)):
            cells.append(cur)
            cur = [t]
        else:
            cur.append(t)
    cells.append(cur)
    return [{'x0': c[0][0], 'x1': max(x[2] for x in c), 'text': ' '.join(x[4] for x in c).strip(),
             'score': min(x[5] for x in c)} for c in cells]


SEM_LABEL = ['1-1', '1-2', '2-1', '2-2', '3-1', '3-2']


def _header_info(rows):
    """머리글 행에서 열 구간을 찾는다. (교과, 유형, 과목, 학기 6열)"""
    for ri, row in enumerate(rows):
        joined = ' '.join(t[4] for t in row)
        if '학기' not in joined:
            continue
        sem_tokens = [t for t in row if re.fullmatch(r'[1-3Ⅰ-Ⅲ]?학기', t[4].replace(' ', ''))
                      or (len(t[4].replace(' ', '')) <= 3 and t[4].replace(' ', '').endswith('학기') and '별' not in t[4] and '당' not in t[4])]
        if len(sem_tokens) < 4:
            continue
        header_bottom = max(t[3] for t in row)
        grade_tokens = [t for t in row if re.fullmatch(r'[123]학년', t[4].replace(' ', ''))]
        if len(sem_tokens) >= 6:
            sem_tokens = sorted(sem_tokens, key=_center)[:6]
        cols = {'sem': [_center(t) for t in sem_tokens], 'header_bottom': header_bottom, 'row_index': ri}
        # 같은 페이지 위쪽 행에서 유형·교과 머리글을 찾는다
        for rr in rows[max(0, ri - 3):ri + 1]:
            for t in rr:
                t4 = t[4].replace(' ', '')
                if t4 in ('유형', '과목유형'):
                    cols['type'] = _center(t)
                if t4 in ('교과(군)', '교과', '교과영역', '교과군'):
                    cols['gua'] = _center(t)
                if t4 in ('세부', '교과목', '과목명', '과목', '교과목명', '세부교과목', '세부과목명'):
                    cols.setdefault('subject_spans', []).append((t[0], t[2]))
                if t4 == '선택':
                    cols['sel'] = _center(t)
                if t4 in ('기준', '기준학점', '단위', '운영', '운영학점', '배당학점') or '학점' in t4:
                    cols.setdefault('credit_x', []).append(t[0])
                    cols.setdefault('anchors', []).append(_center(t))
                    cols.setdefault('credit_cols', []).append(_center(t))
        if 'subject_spans' not in cols and 'type' in cols:
            n_sem = len(cols['sem'])
            half = ((cols['sem'][1] - cols['sem'][0]) / 2) if n_sem >= 2 else 20
            cols['subject'] = (cols['type'] + 6, cols['sem'][0] - half - 4)
            if grade_tokens:
                cols['grades'] = [_center(t) for t in sorted(grade_tokens, key=_center)]
            return cols
        if 'subject_spans' not in cols and 'type' not in cols:
            # 머리글 글자가 쪼개진 표: 표 머리글 위치(위쪽)이고 학년 표기가 있을 때만 '왼쪽 영역'으로 과목 열을 추정한다
            near_grade = any(re.fullmatch(r'[123]\s?학년', t[4]) for rr in rows[max(0, ri - 2):ri + 1] for t in rr)
            if len(cols['sem']) >= 4 and ri <= 12 and near_grade:
                cols['left_only'] = True
                return cols
            continue
        sx0 = min(s[0] for s in cols['subject_spans'])
        sx1 = max(s[1] for s in cols['subject_spans'])
        n_sem = len(cols['sem'])
        half = ((cols['sem'][1] - cols['sem'][0]) / 2) if n_sem >= 2 else 20
        right = cols['sem'][0] - half - 4
        if cols.get('credit_x'):
            right = min(right, min(cols['credit_x']) - 8)
        if cols.get('sel') is not None:
            right = min(right, cols['sel'] - 12)
        cols['subject'] = (sx0 - 14, right)
        if grade_tokens:
            cols['grades'] = [(_center(t)) for t in sorted(grade_tokens, key=_center)]
        return cols
    return None


def _col_of(x, sem_cols, anchors=(), tol=None):
    if not sem_cols:
        return None
    if tol is None:
        tol = 22
    best, bd = None, 1e9
    for i, c in enumerate(sem_cols):
        d = abs(x - c)
        if d < bd:
            best, bd = i, d
    if bd > tol:
        return None
    for a in anchors:
        if abs(x - a) < bd:
            return None
    return best


def _table_rows(rows, cols):
    out_rows = []
    last_gua = ''
    sem_tol = None
    if len(cols['sem']) >= 2:
        sp = (cols['sem'][-1] - cols['sem'][0]) / (len(cols['sem']) - 1)
        sem_tol = max(8.0, sp * 0.42)
    # 기준·운영 학점 열 위치를 데이터에서 확인해 과목 열의 오른쪽 경계를 좁힌다
    if 'subject' in cols:
        num_starts = []
        for row in rows:
            for c in _join_cells(row):
                if re.fullmatch(r'\d+(\.\d+)?', c['text']) and c['x1'] <= cols['sem'][0] + 2:
                    num_starts.append(c['x0'])
        if num_starts:
            num_starts.sort()
            right = num_starts[len(num_starts) // 2] - 6
            if right > cols['subject'][0] + 30:
                cols['subject'] = (cols['subject'][0], min(cols['subject'][1], right))
    RE_PICK = re.compile(r'택\s*([1-9])|([1-9])\s*과목\s*선택|\d+\s*과목\s*중\s*([1-9])|[1-9]\s*택\s*([1-9])')
    for ridx, row in enumerate(rows):
        cells = _join_cells(row)
        if not cells:
            continue
        joined = ' '.join(c['text'] for c in cells)
        if re.search(r'학기별\s*총|교과이수학점\s*총|학년별\s*총|총\s*이수|총\s*계|이수\s*(?:단위|학점)\s*계|창의적\s*체험활동', joined):
            continue
        if re.search(r'소\s*계|교과이수학점\s*소계', joined):
            continue
        mp = RE_PICK.search(joined)
        pick_lim = int(next(g for g in mp.groups() if g)) if mp else None
        subj, typ, gua = '', '', ''
        sems = [None] * 6
        if 'subject' not in cols:
            left = [c for c in cells if c['x1'] <= (cols['sem'][0] - 4)]
            texts = [c for c in left if not re.fullmatch(r'[\d\s.~\-]+', c['text'])]
            TYPE_WORDS = {'공통', '일반', '진로', '융합', '전문', '교양', '택1일반', '택1공통', '택1진로'}
            if texts:
                tset = [c for c in texts if re.sub(r'[^가-힣]', '', c['text']) in TYPE_WORDS]
                rest = [c for c in texts if c not in tset]
                if tset and rest:
                    subj = rest[0]['text']
                    typ = tset[-1]['text']
                    gua = rest[1]['text'] if len(rest) > 1 else ''
                else:
                    subj = texts[-1]['text']
                    if len(texts) >= 2:
                        gua = texts[0]['text']
            for c in cells:
                xc = (c['x0'] + c['x1']) / 2
                k = _col_of(xc, cols['sem'], cols.get('anchors', ()), sem_tol)
                if k is not None and re.fullmatch(r'\d+(\.\d+)?', c['text']):
                    sems[k] = float(c['text'])
            if gua:
                last_gua = gua
            if subj:
                out_rows.append({'subject': subj, 'type': typ, 'gua': gua or last_gua, 'sems': sems,
                                 'credits': [v for v in sems], 'pickLimit': pick_lim,
                                 'rowRef': f'row {ridx + 1}', 'y': row[0][1]})
            continue
        credit = None
        for c in cells:
            xc = (c['x0'] + c['x1']) / 2
            if 'subject' in cols and cols['subject'][0] - 6 <= xc <= cols['subject'][1]:
                subj = (subj + ' ' + c['text']).strip()
            elif abs(xc - cols.get('type', -999)) <= 14:
                typ = c['text']
            elif abs(xc - cols.get('gua', -999)) <= 16:
                gua = c['text']
            else:
                k = _col_of(xc, cols['sem'], cols.get('anchors', ()), sem_tol)
                if k is not None and re.fullmatch(r'\d+(\.\d+)?', c['text']):
                    sems[k] = float(c['text'])
                elif re.fullmatch(r'\d+(\.\d+)?', c['text']):
                    # 기준·운영 학점 열(Phase 3)
                    for cc in cols.get('credit_cols', ()):
                        if abs(xc - cc) <= 22:
                            credit = float(c['text'])
                            break
        if gua:
            last_gua = gua
        elif subj:
            gua = last_gua
        if subj:
            out_rows.append({'subject': subj, 'type': typ, 'gua': gua, 'sems': sems,
                             'credit': credit, 'credits': [v for v in sems],
                             'pickLimit': pick_lim, 'rowRef': f'row {ridx + 1}', 'y': row[0][1]})
    return out_rows


def _title_of(rows, upto):
    bits = []
    for row in rows[:upto]:
        bits.append(' '.join(t[4] for t in row))
    return ' '.join(bits)


def extract_tables(path, dpi=300, verbose=False, pages=None):
    if pages is None:
        pages = page_tokens(path, dpi=dpi)
    tables = []
    prev_text = ''
    for p in pages:
        for tokens, src in ((p['tokens'], p['source']), (p.get('alt'), 'text')):
            if not tokens:
                continue
            rows = _rows(tokens)
            cols = _header_info(rows)
            if not cols:
                continue
            out_rows = _table_rows(rows[cols['row_index'] + 1:], cols)
            if len(out_rows) < 5:
                continue
            title = _title_of(rows, cols['row_index'])
            page_text = ' '.join(t[4] for t in p['tokens'])
            m = (re.search(r'(20\d\d)\s*학년도?\s*(?:입학|신입생)', title)
                 or re.search(r'(20\d\d)\s*학년도?\s*(?:입학|신입생)', page_text)
                 or re.search(r'(20\d\d)\s*학년도?\s*(?:입학|신입생)', prev_text[-800:]))
            tables.append({'page': p['page'], 'source': src, 'cohort': m.group(1) if m else None,
                           'title': title[-120:], 'rows': out_rows})
            if verbose:
                print(f"page {p['page']} ({src}) cohort={tables[-1]['cohort']} rows={len(out_rows)}")
            break
        prev_text = ' '.join(t[4] for t in (p.get('tokens') or []))
    return tables


if __name__ == '__main__':
    path = sys.argv[1]
    for t in extract_tables(path, verbose=True):
        print('---', t['page'], t['cohort'], t['title'][-50:])
        for r in t['rows'][:12]:
            print('   ', r['gua'], '|', r['type'], '|', r['subject'], '|', r['sems'])
