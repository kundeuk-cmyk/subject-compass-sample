#!/usr/bin/env python3
"""내려받은 공시 첨부파일(PDF/HWP/HWPX/XLSX/ZIP)에서 2028 대입 대상(2025학년도 입학생) 편제 과목을 뽑는다.

결과 상태
  verified : 편제표 표 구조(학기 열)까지 인식 → 과목 + 학년/학기 귀속
  partial  : 문서에서 과목명은 확인했으나 학년·학기 귀속 미확인
  needs_manual : 파일이 스캔 이미지·변환 불가 형식이거나 편제 자료가 없음
"""
import json, os, re, sys, zipfile, io
import pymupdf

BASE = os.path.dirname(__file__) + '/..'
OUT = os.path.join(BASE, 'out')
FILES = os.path.join(OUT, 'files')

ROMAN = {'Ⅰ': '1', 'Ⅱ': '2', 'Ⅲ': '3', 'Ⅳ': '4', 'Ⅴ': '5', 'Ⅵ': '6'}


def norm_subj(s):
    s = s.replace('\u00a0', ' ').replace('\u3000', ' ').strip()
    s = re.sub(r'\(택\s*\d+\)', '', s)
    s = re.sub(r'\(\s*택\d\s*\)', '', s)
    s = re.sub(r'\s+', ' ', s)
    s = s.strip(' ,.·ㆍ-*')
    return s


def key_of(s):
    k = norm_subj(s)
    for a, b in ROMAN.items():
        k = k.replace(a, b)
    k = k.replace('·', '').replace('ㆍ', '').replace(' ', '')
    k = k.replace('（', '(').replace('）', ')')
    return k


# ---------- 파일 → 페이지별 텍스트 ----------
def pdf_pages(path):
    doc = pymupdf.open(path)
    pages = []
    for i, p in enumerate(doc):
        pages.append({'text': p.get_text(), 'page': i + 1, 'images': len(p.get_images()), 'chars': len(p.get_text())})
    return pages


def hwp_text(path):
    import hwp5
    return hwp5.extract(path).encode('utf-8', 'ignore').decode('utf-8')


def hwpx_text(path):
    out = []
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if re.search(r'Contents/section\d+\.xml$', n)]
        for n in sorted(names):
            xml = z.read(n).decode('utf-8', 'ignore')
            xml = re.sub(r'<hp:lineBreak/>', '\n', xml)
            xml = re.sub(r'<hp:tab/>', ' ', xml)
            xml = re.sub(r'</hp:p>', '\n', xml)
            txt = re.sub(r'<[^>]+>', '', xml)
            out.append(txt)
    return '\n'.join(out)


def xlsx_lines(path):
    """엑셀도 PDF·HWP처럼 '한 셀 = 한 줄' 순서로 펼쳐 편제표 행 순서를 유지한다."""
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)
    lines = []
    for ws in wb.worksheets:
        lines.append(f'[시트] {ws.title}')
        for row in ws.iter_rows(values_only=True):
            vals = ['' if v is None else str(v).strip() for v in row]
            if any(vals):
                lines.extend(v for v in vals if v)
    return '\n'.join(lines)


def zip_member_text(path):
    """zip 안의 문서를 꺼내 텍스트로"""
    texts = []
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if n.endswith('/'):
                continue
            data = z.read(n)
            low = n.lower()
            tmp = os.path.join('/tmp', os.path.basename(n))  # noqa: S108
            try:
                if low.endswith('.pdf'):
                    open(tmp, 'wb').write(data)
                    texts += [p['text'] for p in pdf_pages(tmp)]
                elif low.endswith(('.hwp', '.hwpx')):
                    open(tmp, 'wb').write(data)
                    texts.append(hwpx_text(tmp) if low.endswith('.hwpx') else hwp_text(tmp))
                elif low.endswith(('.xlsx', '.xls')):
                    open(tmp, 'wb').write(data)
                    texts.append(xlsx_lines(tmp))
            except Exception:
                continue
            finally:
                if os.path.exists(tmp):
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass
    return '\n'.join(texts)


def file_text(path):
    low = path.lower()
    with open(path, 'rb') as f:
        head = f.read(8)
    if head[:4] == b'%PDF':
        return '\n'.join(p['text'] for p in pdf_pages(path)), 'pdf'
    if head[:2] == b'PK':
        # hwpx / xlsx / zip 판별
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
        if any(n.startswith('Contents/') for n in names):
            return hwpx_text(path), 'hwpx'
        if any(n.startswith('xl/') for n in names):
            return xlsx_lines(path), 'xlsx'
        return zip_member_text(path), 'zip'
    if head[:4] == b'\xd0\xcf\x11\xe0':
        if low.endswith('.xls'):
            return xlsx_lines(path), 'xls'
        return hwp_text(path), 'hwp'
    return '', 'unknown'


# ---------- 후보 과목명 수집 ----------
TYPE_WORDS = {'공통', '일반', '진로', '융합', '교양', '진로선택', '일반선택', '융합선택', '공통과목',
              '선택', '기본', '심화', '전문', '학교지정', '학생선택', '자율'}
BAD_WORDS = ('구분', '교과', '영역', '과목', '유형', '세부', '기준', '운영', '학점', '이수', '학기', '학년',
             '학교', '지정', '선택과목', '소계', '합계', '창의적', '편성', '비고', '특목', '전공', '계열',
             '단위', '시간', '필수', '자율', '계', '합', '내용', '방법', '평가', '운영계획', '목록', '번호')


def is_number(t):
    t = t.replace(' ', '')
    return bool(re.fullmatch(r'-?\d+(\.\d+)?', t))


def looks_like_subject(t):
    t = norm_subj(t)
    if not (1 <= len(t) <= 24):
        return False
    if is_number(t):
        return False
    if any(b == t for b in BAD_WORDS):
        return False
    if re.search(r'(구분|교과\(군\)|영역|과목 유형|세부 교과목|기준 학점|운영 학점|이수 학점|필수 이수)$', t):
        return False
    if re.fullmatch(r'[\d\s\-\[\]().·,~]+', t):
        return False
    if '학점' in t or '단위' in t and len(t) < 8:
        return False
    return True


def parse_rows(lines, require_type=True):
    """(과목명, 학기셀 6개 or None, 택 조건 여부) 추출"""
    rows = []
    i = 0
    n = len(lines)
    while i < n - 2:
        cur = norm_subj(lines[i])
        nxt = norm_subj(lines[i + 1])
        nxt2 = norm_subj(lines[i + 2]) if i + 2 < n else ''
        prev = norm_subj(lines[i - 1]) if i > 0 else ''
        if (looks_like_subject(cur) and is_number(nxt) and is_number(nxt2)
                and (prev in TYPE_WORDS or not require_type)):
            credits = [nxt, nxt2]
            cells, j = [], i + 3
            while j < n and len(cells) < 10:
                t = norm_subj(lines[j])
                if is_number(t) or t in ('　', '') or re.search(r'택\s*\d', t) or t in ('-', '–'):
                    cells.append(t)
                    j += 1
                else:
                    break
            rows.append({'subject': cur, 'credits': credits, 'cells': cells})
            i = j
            continue
        i += 1
    return rows


def _fnum(t):
    try:
        return float(str(t).replace(',', '').strip())
    except (TypeError, ValueError):
        return None


def cells_to_grade(cells):
    """학기 셀 6개 → (학년, 학기목록, 조건부)"""
    cond = any(re.search(r'택\s*\d', c) for c in cells)
    has_cond_text = [c for c in cells if re.search(r'택\s*\d', c)]
    val = [c for c in cells if _fnum(c) is not None and _fnum(c) > 0]
    if len(cells) < 6:
        return None, None, cond
    grades = []
    for k in range(6):
        v = _fnum(cells[k])
        if v is not None and v > 0:
            grades.append(k // 2 + 1)
    grades = sorted(set(grades))
    return (grades or None), [k for k in range(6) if (_fnum(cells[k]) or 0) > 0], cond


CREDIT_PAREN = re.compile(r'^(.{2,24}?)\s*[\(（]\s*(\d+(?:\.\d+)?)\s*[\)）]$')


def parse_subject_list(lines):
    """'과목명(학점)' 형식의 개설 과목 목록(예: 하나고 '3년간 개설 과목') 추출"""
    out = {}
    for l in lines:
        m = CREDIT_PAREN.match(norm_subj(l))
        if not m:
            continue
        name = norm_subj(m.group(1))
        if not looks_like_subject(name) or is_number(name):
            continue
        if name in ('음악', '미술') and m.group(2) in ('2',):
            pass
        out[key_of(name)] = {'name': name, 'grades': None, 'conditional': False,
                             'credits': [m.group(2), m.group(2)]}
    return out


def cohort_slice(lines, year):
    """'2025학년도 입학' 구간만 잘라낸다"""
    pat = re.compile(rf'{year}학년도?\s*입학|{year}년?\s*입학')
    allpat = re.compile(r'20\d\d학년도?\s*입학|20\d\d년?\s*입학')
    idx = [i for i, l in enumerate(lines) if pat.search(l)]
    if not idx:
        return None
    seg = []
    for start in idx:
        end = len(lines)
        for i in range(start + 1, len(lines)):
            if allpat.search(lines[i]) and not pat.search(lines[i]):
                end = i
                break
        seg.extend(lines[start:end])
    return seg


def parse_doc(path):
    text, kind = file_text(path)
    if not text.strip() or len(re.sub(r'\s', '', text)) < 200:
        reason = ('스캔 이미지 PDF로 텍스트 층이 없음' if kind == 'pdf'
                  else f'{kind} 문서에서 텍스트를 얻지 못함(스캔 이미지·변환 불가 형식)')
        return {'status': 'needs_manual', 'format': kind, 'cohortYear': None, 'subjects': {},
                'chars': len(text), 'reason': reason}
    lines = [norm_subj(l) for l in text.split('\n')]
    lines = [l for l in lines if l]
    used_year, seg = None, None
    for y in ('2025', '2026'):
        s = cohort_slice(lines, y)
        if s and len(s) > 20:
            used_year, seg = y, s
            break
    target = seg if seg else lines
    rows = parse_rows(target)
    if len(rows) < 8:
        rows = parse_rows(target, require_type=False)
        tight = False
    if len(rows) < 8 and seg:
        rows = parse_rows(lines, require_type=False)
        used_year = None
    subs = {}
    if len(rows) < 20:
        alt = parse_subject_list(seg if seg else lines)
        if len(alt) > len(rows):
            subs = dict(alt)
            rows = []
    for r in rows:
        k = key_of(r['subject'])
        grades, cells_idx, cond = cells_to_grade(r['cells'])
        rec = subs.get(k)
        if rec:
            rec['grades'] = sorted(set((rec['grades'] or []) + (grades or []))) or None
            rec['conditional'] = rec['conditional'] or cond
        else:
            subs[k] = {'name': norm_subj(r['subject']), 'grades': grades, 'conditional': cond,
                       'credits': r['credits']}
    has_grade = any(s['grades'] for s in subs.values())
    if len(subs) < 5:
        status = 'needs_manual'
    elif used_year == '2025' and len(subs) >= 20:
        status = 'verified'
    else:
        status = 'partial'
    if not subs:
        reason = '문서에서 과목 편제 행을 찾지 못함'
    elif used_year == '2025':
        reason = '' if has_grade else '과목은 확인했으나 학년·학기 귀속 미확인'
    elif used_year == '2026':
        reason = '2028 대입 대상(2025학년도 입학생) 편제표 미공시 — 2026학년도 입학생 편제표로 대체'
    else:
        reason = '입학생 연도 구분 표제 미확인 — 문서 전체에서 과목명만 추출'
    return {
        'status': status,
        'format': kind,
        'cohortYear': used_year,
        'subjects': subs,
        'chars': len(text),
        'reason': reason,
    }


def main():
    schools = json.load(open(os.path.join(OUT, 'schools_base.json')))
    harvest = json.load(open(os.path.join(OUT, 'harvest.json')))
    out = []
    for s in schools:
        h = harvest.get(s['shlIdfCd'], {})
        rec = dict(s)
        rec['students'] = (h.get('counts') or {}).get('students')
        rec['classes'] = (h.get('counts') or {}).get('classes')
        rec['sourceFiles'] = [{'title': d['title'], 'file': d['file']} for d in h.get('downloaded', [])]
        best = None
        errors = []
        for d in h.get('downloaded', []):
            path = os.path.join(FILES, d['file'])
            if not os.path.exists(path):
                continue
            try:
                res = parse_doc(path)
            except Exception as e:
                errors.append(f"{d['title']}: {type(e).__name__} {str(e)[:80]}")
                continue
            res['file'] = d['title']
            if res['status'] == 'verified' and len(res['subjects']) >= 10:
                best = res
                break
            if best is None or len(res.get('subjects', {})) > len(best.get('subjects', {})):
                best = res
        if best is None:
            rec['dataStatus'] = 'needs_manual'
            rec['reason'] = '2-가 공시 첨부파일 없음 또는 내려받기 실패' + (' / ' + '; '.join(errors) if errors else '')
            rec['subjects'] = {}
        else:
            rec['dataStatus'] = best['status']
            rec['parseFormat'] = best['format']
            rec['cohortYear'] = best.get('cohortYear')
            rec['sourceFile'] = best['file']
            rec['subjects'] = best['subjects']
            rec['reason'] = best.get('reason', '')
            if best['status'] != 'verified':
                rec['reason'] = (rec['reason'] + ' ').strip() or '학년·학기 귀속 미확인'
        out.append(rec)
        print(f"{s['name']}: {rec['dataStatus']} ({rec.get('parseFormat')}) subjects={len(rec['subjects'])} "
              f"cohort={rec.get('cohortYear')} {rec.get('reason','')[:60]}", flush=True)
    json.dump(out, open(os.path.join(OUT, 'schools_parsed.json'), 'w'), ensure_ascii=False, indent=1)
    from collections import Counter
    print(Counter(r['dataStatus'] for r in out))
    print('총 과목명', len({k for r in out for k in r['subjects']}))


if __name__ == '__main__':
    main()
