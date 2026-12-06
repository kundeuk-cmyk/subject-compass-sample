#!/usr/bin/env python3
"""격자(행×열) 형태로 얻은 표(XLSX·HWPX·HWP→HTML)에서 편제표를 읽는다.

`tbl.py`가 PDF의 좌표로 하는 일을, 셀 주소가 있는 문서에서는 셀 주소로 한다.
"""
import html as htmllib
import io, json, os, re, subprocess, zipfile
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
HWP_HTML = os.environ.get('HWP5HTML') or 'hwp5html'


# ---------- 문서 → 격자 + 표 앞 텍스트 ----------
def grids_xlsx(path):
    import openpyxl
    out = []
    wb = openpyxl.load_workbook(path, data_only=True)
    for ws in wb.worksheets:
        grid = [[('' if v is None else str(v)).replace('\n', ' ').strip() for v in row]
                for row in ws.iter_rows(values_only=True)]
        # 병합 셀: 왼쪽 위 값만 있으므로 값을 채워 넣는다
        for rng in ws.merged_cells.ranges:
            v = grid[rng.min_row - 1][rng.min_col - 1] if rng.min_row - 1 < len(grid) else ''
            if not v:
                continue
            for r in range(rng.min_row - 1, min(rng.max_row, len(grid))):
                for c in range(rng.min_col - 1, min(rng.max_col, len(grid[r]) if r < len(grid) else 0)):
                    if not grid[r][c]:
                        grid[r][c] = v
        prelude = ws.title + ' || ' + ' '.join(' '.join(r) for r in grid[:6])
        out.append({'grid': grid, 'prelude': prelude, 'where': ws.title})
    return out


HP = '{http://www.hancom.co.kr/hwpml/2011/paragraph}'


def grids_hwpx(path):
    out = []
    with zipfile.ZipFile(path) as z:
        names = sorted(n for n in z.namelist() if re.search(r'Contents/section\d+\.xml$', n))
        for n in names:
            xml = z.read(n).decode('utf-8', 'ignore')
            # 표 앞 문단 텍스트(연도 표제 확인용)
            for m in re.finditer(r'<hp:tbl.*?</hp:tbl>', xml, re.S):
                block = m.group(0)
                grid = _hwpx_grid(block)
                if grid:
                    # 표 바로 앞 문단(연도 표제)만 남기되 깨진 선두 XML 조각·직전 표 내부 속성을 배제
                    raw_slice = xml[max(0, m.start() - 20000):m.start()]
                    last_tbl_end = raw_slice.rfind('</hp:tbl>')
                    if last_tbl_end >= 0:
                        inter_raw = raw_slice[last_tbl_end + len('</hp:tbl>'):]
                        inter_clean = htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', inter_raw))).strip()
                    else:
                        inter_clean = ''
                    if len(inter_clean) >= 8:
                        before = inter_clean[-1500:]
                    else:
                        safe_slice = re.sub(r'^[^<]*>', ' ', raw_slice)
                        before = htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', safe_slice))).strip()[-1500:]
                    out.append({'grid': grid, 'prelude': before, 'where': n})
    return out


def _hwpx_grid(block):
    rows = re.findall(r'<hp:tr.*?</hp:tr>', block, re.S)
    if not rows:
        return None
    cells = []
    nrow = ncol = 0
    for tr in rows:
        for tc in re.findall(r'<hp:tc.*?</hp:tc>', tr, re.S):
            am = re.search(r'<hp:cellAddr[^>]*>', tc)
            sm = re.search(r'<hp:cellSpan[^>]*>', tc)
            r = int(re.search(r'rowAddr="(\d+)"', am.group(0)).group(1)) if am and 'rowAddr' in am.group(0) else 0
            c = int(re.search(r'colAddr="(\d+)"', am.group(0)).group(1)) if am and 'colAddr' in am.group(0) else 0
            rs = int(re.search(r'rowSpan="(\d+)"', sm.group(0)).group(1)) if sm and 'rowSpan' in sm.group(0) else 1
            cs = int(re.search(r'colSpan="(\d+)"', sm.group(0)).group(1)) if sm and 'colSpan' in sm.group(0) else 1
            parts = re.findall(r'<hp:t>(.*?)</hp:t>', tc, re.S)
            txt = htmllib.unescape(re.sub(r'<[^>]+>', '', ' '.join(parts)))
            txt = re.sub(r'[\u3000\u00a0]', ' ', txt)
            txt = re.sub(r'\s+', ' ', txt).strip()
            cells.append((r, c, max(rs, 1), max(cs, 1), txt))
            nrow = max(nrow, r + max(rs, 1))
            ncol = max(ncol, c + max(cs, 1))
    rc = re.search(r'rowCnt="(\d+)"', block)
    cc = re.search(r'colCnt="(\d+)"', block)
    if rc and cc:
        nrow = max(nrow, int(rc.group(1)))
        ncol = max(ncol, int(cc.group(1)))
    if not cells:
        return None
    grid = [['' for _ in range(ncol)] for _ in range(nrow)]
    for r, c, rs, cs, txt in cells:
        if not txt:
            continue
        for i in range(r, min(r + rs, nrow)):
            for j in range(c, min(c + cs, ncol)):
                if not grid[i][j]:
                    grid[i][j] = txt
    return grid


HWP_PROC = os.environ.get('HWP5PROC') or 'hwp5proc'


def _hwp_xml_tables(xml):
    """hwp5proc xml 결과에서 표를 격자로 뽑는다."""
    out = []
    pos = 0
    while True:
        i = xml.find('<TableControl', pos)
        if i < 0:
            break
        depth, j = 1, i + 1
        while depth and j > 0:
            nxt_open = xml.find('<TableControl', j)
            nxt_close = xml.find('</TableControl>', j)
            if nxt_close < 0:
                break
            if 0 <= nxt_open < nxt_close:
                depth += 1
                j = nxt_open + 1
            else:
                depth -= 1
                j = nxt_close + len('</TableControl>')
                if depth == 0:
                    break
        block = xml[i:j]
        out.append((block, i))
        pos = j
    tables = []
    for block, _pos in out:
        tb = re.search(r'<TableBody[^>]*>', block)
        nrow = ncol = 0
        if tb:
            rm = re.search(r'rows="(\d+)"', tb.group(0))
            cm = re.search(r'cols="(\d+)"', tb.group(0))
            nrow = int(rm.group(1)) if rm else 0
            ncol = int(cm.group(1)) if cm else 0
        cells = []
        for m in re.finditer(r'<TableCell[^>]*>', block):
            attrs = m.group(0)
            def g(k, d='1'):
                mm = re.search(k + r'="(\d+)"', attrs)
                return int(mm.group(1)) if mm else int(d)
            # hwp5proc 는 셀 주소를 row·col 속성으로 준다. (이전 구현은 col 값을 행으로 읽어
            # 표가 대각선으로 밀리는 오류가 있었다 — Phase 3에서 수정)
            r = g('row', '0')
            c = g('col', '0')
            cs, rs = g('colspan'), g('rowspan')
            # 셀 본문: 다음 TableCell/TABLE 닫힘 전까지
            body_start = m.end()
            nxt = re.search(r'<TableCell|<\/TableRow|<\/TableBody', block[body_start:])
            body = block[body_start: body_start + nxt.start()] if nxt else block[body_start:]
            txts = re.findall(r'<Text[^>]*>(.*?)</Text>', body, re.S)
            txt = htmllib.unescape(re.sub(r'<[^>]+>', '', ' '.join(txts)))
            txt = re.sub(r'[\u3000\u00a0]', ' ', txt)
            txt = re.sub(r'\s+', ' ', txt).strip()
            cells.append((r, c, rs, cs, txt))
            nrow = max(nrow, r + rs)
            ncol = max(ncol, c + cs)
        if not cells:
            continue
        grid = [['' for _ in range(ncol)] for _ in range(nrow)]
        for r, c, rs, cs, txt in cells:
            if not txt:
                continue
            for i2 in range(r, min(r + rs, nrow)):
                for j2 in range(c, min(c + cs, ncol)):
                    if not grid[i2][j2]:
                        grid[i2][j2] = txt
        tables.append((grid, _pos))
    return tables


def grids_xls(path):
    """구형 엑셀(.xls) — xlrd 로 시트별 격자를 읽는다."""
    import xlrd
    out = []
    book = xlrd.open_workbook(path)
    for sh in book.sheets():
        grid = []
        for r in range(sh.nrows):
            row = []
            for c in range(sh.ncols):
                v = sh.cell_value(r, c)
                if isinstance(v, float) and v == int(v):
                    v = str(int(v))
                row.append(re.sub(r'\s+', ' ', str(v)).strip())
            grid.append(row)
        # 병합 셀 값 채우기
        for rlo, rhi, clo, chi in getattr(sh, 'merged_cells', []):
            v = grid[rlo][clo] if rlo < len(grid) and clo < len(grid[rlo]) else ''
            if not v:
                continue
            for r in range(rlo, min(rhi, len(grid))):
                for c in range(clo, min(chi, len(grid[r]))):
                    if not grid[r][c]:
                        grid[r][c] = v
        prelude = sh.name + ' || ' + ' '.join(' '.join(r) for r in grid[:6])
        out.append({'grid': grid, 'prelude': prelude, 'where': sh.name})
    return out


def grids_hwp(path, cache_dir=None):
    """순수 파이썬(hwp_native)으로 HWP5 바이너리 표 격자를 뽑는다. 실패 시 hwp5proc/html 폴백."""
    import hashlib
    key = hashlib.sha1(os.path.abspath(path).encode()).hexdigest()[:16] + '_v3'
    cache_dir = cache_dir or os.path.join(BASE, 'build', 'hwp_grid3')
    os.makedirs(cache_dir, exist_ok=True)
    cp = os.path.join(cache_dir, key + '.json')
    if os.path.exists(cp):
        try:
            cached = json.load(open(cp, encoding='utf-8'))
            if cached:
                return cached
        except Exception:
            pass
    try:
        import hwp_native
        out = hwp_native.grids_hwp(path)
        if out:
            tmp_cp = cp + '.tmp'
            with open(tmp_cp, 'w', encoding='utf-8', errors='replace') as wf:
                json.dump(out, wf, ensure_ascii=False)
            os.replace(tmp_cp, cp)
            return out
    except Exception:
        pass
    try:
        r = subprocess.run([HWP_PROC, 'xml', os.path.abspath(path)], capture_output=True, timeout=280)
        xml = r.stdout.decode('utf-8', 'replace')
        grids = _hwp_xml_tables(xml) if xml.strip() else []
        if grids:
            out = []
            for g, pos in grids:
                before = xml[max(0, pos - 20000):pos]
                plain = htmllib.unescape(re.sub(r'<[^>]+>', ' ', before))
                plain = re.sub(r'\s+', ' ', plain)[-1500:]
                out.append({'grid': g, 'prelude': plain, 'where': 'hwp'})
            json.dump(out, open(cp, 'w', encoding='utf-8'), ensure_ascii=False)
            return out
    except Exception:
        pass
    out = grids_hwp_html(path, cache_dir)
    if out:
        json.dump(out, open(cp, 'w', encoding='utf-8'), ensure_ascii=False)
    return out


def grids_hwp_html(path, cache_dir=None):
    import tempfile, shutil
    tmp = tempfile.mkdtemp()
    try:
        try:
            r = subprocess.run([HWP_HTML, '--output', os.path.join(tmp, 'out'), os.path.abspath(path)],
                               capture_output=True, timeout=300)
        except OSError:
            return []
        idx = os.path.join(tmp, 'out', 'index.xhtml')
        if not os.path.exists(idx):
            return []
        x = open(idx, encoding='utf-8', errors='replace').read()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    out = []
    for m in re.finditer(r'<table.*?</table>', x, re.S):
        prelude = re.sub(r'<[^>]+>', ' ', x[max(0, m.start() - 4000):m.start()])
        prelude = htmllib.unescape(re.sub(r'\s+', ' ', prelude))
        grid = _html_grid(m.group(0))
        if grid:
            out.append({'grid': grid, 'prelude': prelude, 'where': 'html'})
    return out


def _html_grid(table_html):
    rows = re.findall(r'<tr.*?</tr>', table_html, re.S)
    if not rows:
        return None
    grid, pending = [], {}
    for ri, tr in enumerate(rows):
        row = []
        for attr, cell in re.findall(r'<t[dh]([^>]*)>(.*?)</t[dh]>', tr, re.S):
            txt = htmllib.unescape(re.sub(r'<[^>]+>', '', cell))
            txt = re.sub(r'\s+', ' ', txt).strip()
            cs = re.search(r'colspan="(\d+)"', attr)
            cs = int(cs.group(1)) if cs else 1
            row.append(txt)
            for _ in range(cs - 1):
                row.append(txt)
        grid.append(row)
    width = max((len(r) for r in grid), default=0)
    return [r + [''] * (width - len(r)) for r in grid]


# ---------- 격자 → 편제표 ----------
SEM_RE = re.compile(r'^([1-3])?\s?학기$')
GRADE_RE = re.compile(r'^([1-3])\s?학년$')


def _num(t):
    if t is None:
        return None
    m = re.match(r'^\s*(\d+(?:\.\d+)?)', str(t))
    if not m:
        return None
    try:
        v = float(m.group(1))
    except ValueError:
        return None
    return v if v > 0 else None


def find_header(grid):
    for ri, row in enumerate(grid):
        sems = [(ci, txt) for ci, txt in enumerate(row) if SEM_RE.match(txt.strip())]
        if len(sems) < 4:
            continue
        sem_cols = [ci for ci, _ in sems][:6]
        hdr = {'sem': sem_cols, 'row': ri}
        subj_cands = []
        for ci, txt in enumerate(row):
            t = txt.strip()
            tc = re.sub(r'\s+', '', t)
            if '유형' in tc and 'type' not in hdr:
                hdr['type'] = ci
            if ('교과(군)' in tc or '교과군' in tc or '교과영역' in tc) and 'gua' not in hdr:
                hdr['gua'] = ci
            if ('과목명' in tc or '교과목' in tc or tc == '과목' or (tc.endswith('과목') and not any(x in tc for x in ('유형', '구분', '수')))):
                subj_cands.append((1 if '과목명' in tc else 0, ci))
        if subj_cands:
            subj_cands.sort(key=lambda x: (x[0], x[1]), reverse=True)
            hdr['subject'] = subj_cands[0][1]
        if 'subject' not in hdr:
            # 머리글이 위/아래 행에 있는 경우
            for pr in range(max(0, ri - 2), min(len(grid), ri + 2)):
                for ci, txt in enumerate(grid[pr]):
                    tc = re.sub(r'\s+', '', txt.strip())
                    if '과목명' in tc or '교과목' in tc or tc == '과목' or (tc.endswith('과목') and not any(x in tc for x in ('유형', '구분', '수'))):
                        subj_cands.append((1 if '과목명' in tc else 0, ci))
                    if '유형' in tc:
                        hdr.setdefault('type', ci)
                    if '교과(군)' in tc or '교과군' in tc:
                        hdr.setdefault('gua', ci)
            if subj_cands:
                subj_cands.sort(key=lambda x: (x[0], x[1]), reverse=True)
                hdr['subject'] = subj_cands[0][1]
        if 'subject' not in hdr:
            continue
        return hdr
    return None


def parse_grid(grid, prelude=''):
    hdr = find_header(grid)
    if not hdr:
        return None
    rows = []
    last = {'gua': '', 'type': ''}
    for ri in range(hdr['row'] + 1, len(grid)):
        row = grid[ri]
        def cell(k):
            return row[hdr[k]].strip() if k in hdr and hdr[k] < len(row) else ''
        subj = cell('subject')
        joined = ' '.join(row)
        if re.search(r'학기별\s*총|교과이수학점\s*총|학년별\s*총|총\s*이수|총\s*계|이수\s*(?:단위|학점)\s*계|창의적\s*체험활동', joined):
            continue
        if re.search(r'소\s*계|합\s*계', joined):
            continue
        if not subj or SEM_RE.match(subj) or subj in ('과목', '세부 교과목', '교과목'):
            if cell('gua'):
                last['gua'] = cell('gua')
            continue
        sems = [None] * 6
        for i, ci in enumerate(hdr['sem'][:6]):
            dv = _num(row[ci]) if ci < len(row) else None
            if dv:
                sems[i] = dv
        cond = bool(re.search(r'택\s*\d|[1-9]\s*택\s*[1-9]|[1-9]\s*과목\s*선택|\d+\s*과목\s*중\s*[1-9]', joined))
        mpick = re.search(r'택\s*([1-9])|([1-9])\s*과목\s*선택|\d+\s*과목\s*중\s*([1-9])|[1-9]\s*택\s*([1-9])', joined)
        pick_lim = int(next(x for x in mpick.groups() if x)) if mpick else None
        g = cell('gua') or last['gua']
        t = cell('type') or last['type']
        if cell('gua'):
            last['gua'] = cell('gua')
        if cell('type'):
            last['type'] = cell('type')
        rows.append({'subject': re.sub(r'\s*\(\s*택\s*\d\s*\)', '', subj).strip(),
                     'type': t, 'gua': g, 'sems': sems, 'credits': list(sems),
                     'conditional': cond, 'pickLimit': pick_lim, 'rowRef': f'row {ri + 1}'})
    if len(rows) < 4:
        return None
    m = re.search(r'(20\d\d)\s*학년도?\s*(?:입학|신입생)', prelude or '')
    cohort = m.group(1) if m else None
    return {'cohort': cohort, 'rows': rows, 'title': (prelude or '')[-100:]}


def tables_of(path, ext):
    ext = ext.lower()
    if ext in ('.xlsx', '.xls'):
        return [(g['grid'], g['prelude']) for g in (grids_xlsx(path) if ext == '.xlsx' else grids_xls(path))]
    if ext == '.hwpx':
        return [(g['grid'], g['prelude']) for g in grids_hwpx(path)]
    if ext == '.hwp':
        return [(g['grid'], g['prelude']) for g in grids_hwp(path)]
    return []
