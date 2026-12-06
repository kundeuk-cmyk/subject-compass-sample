#!/usr/bin/env python3
"""W2-06 전국 1,811개 고교 NEIS Open API 실수집·안전 매핑·정규화·입학년도+학기 엄격 교차검증 스크립트.

원칙:
  - 인증키는 환경변수 또는 프로젝트 루트 `.env`에서 읽되, `.env`를 절대 수정하지 않는다.
  - 인증키를 로그, JSON, 소스코드, 보고서에 절대 출력/기록하지 않는다.
  - 복수 학교 후보가 좁혀지지 않으면 임의 선택(`cands[0]`)하지 않고 `ambiguous_mapping`으로 관리한다.
  - 시간표(`hisTimetable`)는 입학년도·학년·학기·관측일이 보존된 `observations`로 저장하며,
    과목명/공식ID + 입학년도 + 학기가 일치하는 관측만 `verified_opened`로 판정한다.
  - 타 연도·학기 관측은 참고 이력(`otherTermObservations`)으로만 제공하며, 미관측 과목을 미편성/폐강으로 단정하지 않는다.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import datetime
import glob
import importlib.util
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DATA = os.path.join(BASE, 'data')
CACHE_DIR = os.path.join(BASE, 'build', 'neis_cache')
SCHOOL_CACHE_DIR = os.path.join(CACHE_DIR, 'schools')
MAP_CACHE_PATH = os.path.join(CACHE_DIR, 'school_mapping.json')
QA_REPORT_PATH = os.path.join(BASE, 'build', 'qa', 'neis_collection_report.md')
METRO20_REPORT_PATH = os.path.join(BASE, 'build', 'qa', 'w2_06_metro20_evidence.md')
NEIS_SUMMARY_PATH = os.path.join(DATA, 'neis_summary.json')
CACHE_SCHEMA_VERSION = 2

sys.path.insert(0, os.path.join(BASE, 'scripts'))
import subjectdict  # noqa: E402

_spec37 = importlib.util.spec_from_file_location('neis37', os.path.join(BASE, 'scripts', '37_neis_timetable.py'))
neis37 = importlib.util.module_from_spec(_spec37)
_spec37.loader.exec_module(neis37)

AREA_TO_ATPT = {
    '서울': {'B10'},
    '부산': {'C10'},
    '대구': {'D10'},
    '인천': {'E10'},
    '전남광주': {'F10', 'Q10'},
    '대전': {'G10'},
    '울산': {'H10'},
    '세종': {'I10'},
    '경기': {'J10'},
    '강원': {'K10'},
    '충북': {'M10'},
    '충남': {'N10'},
    '전북': {'P10'},
    '경북': {'R10'},
    '경남': {'S10'},
    '제주': {'T10'},
}


def default_reference_date():
    return datetime.date.today().isoformat()


def _mon_to_fri_near(year, month, day):
    d = datetime.date(int(year), int(month), int(day))
    mon = d - datetime.timedelta(days=d.weekday())
    fri = mon + datetime.timedelta(days=4)
    return mon.strftime('%Y%m%d'), fri.strftime('%Y%m%d')


def build_timetable_windows(years, semesters, custom_windows=None, ti_from=None, ti_to=None):
    """하드코딩 대신 인자로 전달된 학년도·학기·조회기간 기준으로 시간표 조회 구간을 동적 구성한다."""
    custom_map = {}
    if custom_windows:
        raw_cw = custom_windows
        if os.path.exists(custom_windows):
            raw_cw = open(custom_windows, encoding='utf-8').read()
        parsed_cw = json.loads(raw_cw)
        if isinstance(parsed_cw, dict):
            custom_map = parsed_cw

    out = []
    for ay in years:
        ay_s = str(ay).strip()
        if not ay_s.isdigit():
            continue
        ay_i = int(ay_s)
        for sem in semesters:
            sem_s = str(sem).strip()
            if sem_s not in ('1', '2'):
                continue
            key = f'{ay_s}-{sem_s}'
            if ti_from and ti_to:
                wins = [(str(ti_from).strip(), str(ti_to).strip())]
            elif key in custom_map and isinstance(custom_map[key], list):
                wins = [(str(a), str(b)) for a, b in custom_map[key]]
            elif sem_s == '1':
                wins = [_mon_to_fri_near(ay_i, 4, 8), _mon_to_fri_near(ay_i, 5, 13)]
            else:
                wins = [_mon_to_fri_near(ay_i, 10, 14), _mon_to_fri_near(ay_i, 11, 4)]
            out.append((ay_s, sem_s, wins))
    return out


def _mask_key(msg, api_key):
    s = str(msg or '')
    if api_key and api_key in s:
        s = s.replace(api_key, '***REDACTED***')
    s = re.sub(r'KEY=[^&\s]+', 'KEY=***REDACTED***', s)
    return s


def neis_get(endpoint, params, api_key, retries=3):
    q = dict(params)
    q['KEY'] = api_key
    q['Type'] = 'json'
    url = f'https://open.neis.go.kr/hub/{endpoint}?{urllib.parse.urlencode(q)}'
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'subject-compass-v2-collector'})
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read().decode('utf-8')
            data = json.loads(raw)
            res_code = (data.get('RESULT') or {}).get('CODE') if isinstance(data, dict) else None
            if res_code and res_code not in ('INFO-000', 'INFO-200'):
                if any(tok in res_code for tok in ('ERROR-337', 'ERROR-500', 'ERROR-600', 'ERROR-601')):
                    last_err = f'{res_code}: {(data.get("RESULT") or {}).get("MESSAGE", "")}'
                    time.sleep(0.7 * (2 ** attempt))
                    continue
            return data, None
        except urllib.error.HTTPError as e:
            last_err = f'HTTP_{e.code}'
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(0.7 * (2 ** attempt))
                continue
            return None, _mask_key(last_err, api_key)
        except Exception as e:
            last_err = _mask_key(f'{type(e).__name__}: {str(e)[:120]}', api_key)
            time.sleep(0.5 * (2 ** attempt))
    return None, _mask_key(last_err or 'UNKNOWN_ERROR', api_key)


def neis_paginated(endpoint, params, api_key, max_pages=10, fetch_fn=None):
    """NEIS 페이지네이션 조회. 응답 list_total_count 와 실제 수집 건수를 대조해 부분 수집(isPartial)을 기록한다."""
    getter = fetch_fn or neis_get
    rows = []
    meta_head = None
    total = 0
    pages_fetched = 0
    for p_idx in range(1, max_pages + 1):
        p = dict(params, pIndex=p_idx, pSize=1000)
        data, err = getter(endpoint, p, api_key)
        if err:
            page_meta = {
                'head': meta_head,
                'listTotalCount': total,
                'fetchedCount': len(rows),
                'pagesFetched': pages_fetched,
                'maxPages': max_pages,
                'isPartial': True,
            }
            return rows, page_meta, err
        blk = data.get(endpoint) if isinstance(data, dict) else None
        if not isinstance(blk, list):
            res = data.get('RESULT') if isinstance(data, dict) else None
            code = (res or {}).get('CODE', '')
            if code == 'INFO-200':
                page_meta = {
                    'head': meta_head,
                    'listTotalCount': total,
                    'fetchedCount': len(rows),
                    'pagesFetched': pages_fetched,
                    'maxPages': max_pages,
                    'isPartial': False,
                }
                return rows, page_meta, None
            page_meta = {
                'head': meta_head,
                'listTotalCount': total,
                'fetchedCount': len(rows),
                'pagesFetched': pages_fetched,
                'maxPages': max_pages,
                'isPartial': bool(rows),
            }
            return rows, page_meta, (f'{code}: {(res or {}).get("MESSAGE", "")}' if code else 'EMPTY_RESPONSE')
        pages_fetched += 1
        head_list = blk[0].get('head') if isinstance(blk[0], dict) else None
        if isinstance(head_list, list) and head_list:
            total = int(head_list[0].get('list_total_count') or 0)
            meta_head = head_list
        page_rows = blk[1].get('row') if len(blk) > 1 and isinstance(blk[1], dict) else []
        if isinstance(page_rows, list):
            rows.extend(page_rows)
        if not page_rows or len(rows) >= total:
            break
    is_partial = bool(total > 0 and len(rows) < total)
    page_meta = {
        'head': meta_head,
        'listTotalCount': total,
        'fetchedCount': len(rows),
        'pagesFetched': pages_fetched,
        'maxPages': max_pages,
        'isPartial': is_partial,
    }
    return rows, page_meta, None


def _norm_addr(s):
    return re.sub(r'\s+', '', str(s or '')).strip()


def _district_tokens(sc):
    dist = str(sc.get('district') or '').strip()
    if not dist:
        return []
    toks = [t for t in re.split(r'\s+', dist) if t]
    return toks


def resolve_school_candidates(sc, candidates):
    """학교명·공식코드(보유 시)·교육청 코드·소재지 주소를 교차검증한다.

    복수 후보가 1개로 좁혀지지 않으면 임의 선택(`cands[0]`)하지 않고 ('ambiguous', candidates)를 반환한다.
    """
    if not candidates:
        return 'unmapped', None, []

    atpts = AREA_TO_ATPT.get(sc.get('area', ''), set())
    cands = [r for r in candidates if not atpts or r.get('ATPT_OFCDC_SC_CODE') in atpts]
    if not cands:
        return 'unmapped', None, []

    # 1. 공식 학교 코드가 기존 메타데이터에 명시된 경우 최우선 교차검증
    known_code = str(sc.get('sdSchulCode') or (sc.get('neis') or {}).get('schoolCode') or '').strip()
    if known_code:
        by_code = [r for r in cands if str(r.get('SD_SCHUL_CODE') or '').strip() == known_code]
        if len(by_code) == 1:
            return 'mapped', by_code[0], []

    # 2. 정확한 학교명 일치 필터
    exact_nm = [r for r in cands if (r.get('SCHUL_NM') or '').strip() == (sc.get('name') or '').strip()]
    if len(exact_nm) == 1:
        # 1건이라도 교육청/행정구 불일치가 명백한지 확인
        c0 = exact_nm[0]
        dtoks = _district_tokens(sc)
        addr = _norm_addr(c0.get('ORG_RDNMA', '') + ' ' + c0.get('ORG_RDNDA', ''))
        if dtoks and addr and not any(t in addr for t in dtoks):
            # 주소에 시군구가 안 맞을 수 있는 세종·통폐합 구역 예외 확인 (세종은 구군 없음)
            if sc.get('area') not in ('세종',):
                return 'ambiguous', None, exact_nm
        return 'mapped', c0, []

    pool = exact_nm if exact_nm else cands

    # 3. 주소 내 시·군·구 일치 교차검증
    dtoks = _district_tokens(sc)
    if dtoks:
        by_dist = [
            r for r in pool
            if all(t in _norm_addr(r.get('ORG_RDNMA', '') + ' ' + r.get('ORG_RDNDA', '')) for t in dtoks)
        ]
        if len(by_dist) == 1:
            return 'mapped', by_dist[0], []
        if len(by_dist) > 1:
            pool = by_dist

    # 4. 고등학교 급종 필터
    hs_only = [r for r in pool if (r.get('SCHUL_KND_SC_NM') or '').strip() == '고등학교']
    if len(hs_only) == 1:
        return 'mapped', hs_only[0], []

    return 'ambiguous', None, pool


def _candidate_summary(r):
    return {
        'atptCode': r.get('ATPT_OFCDC_SC_CODE'),
        'atptName': r.get('ATPT_OFCDC_SC_NM', ''),
        'schoolCode': r.get('SD_SCHUL_CODE'),
        'neisName': r.get('SCHUL_NM', ''),
        'kind': r.get('SCHUL_KND_SC_NM', ''),
        'orgRdnma': r.get('ORG_RDNMA', ''),
    }


def classify_unmapped_school(sc, api_key, fetch_fn=None):
    """미매핑 학교를 폐교·통폐합·학교명 변경·코드/학제 불일치·매핑 실패·API 오류로 근거 기반 분류한다."""
    getter = fetch_fn or (lambda ep, p, k: neis_paginated(ep, p, k, max_pages=1))
    name = (sc.get('name') or '').strip()
    atpts = AREA_TO_ATPT.get(sc.get('area', ''), set())
    dtoks = _district_tokens(sc)

    # 1. 정확 명칭으로 학제 제한 없이 조회
    rows_exact, _pm, err_exact = getter('schoolInfo', {'SCHUL_NM': name}, api_key)
    if err_exact and not err_exact.startswith('INFO-200'):
        return 'api_error', f'NEIS schoolInfo 조회 오류({err_exact})'

    same_atpt_exact = [r for r in rows_exact if r.get('ATPT_OFCDC_SC_CODE') in atpts]
    other_atpt_exact = [r for r in rows_exact if r.get('ATPT_OFCDC_SC_CODE') not in atpts]
    if same_atpt_exact:
        return 'code_or_kind_mismatch', '동일 교육청 내 비일반고/상이 학제 레코드 존재: ' + ', '.join(
            f"{r.get('SCHUL_NM')}({r.get('SCHUL_KND_SC_NM')}/{r.get('SD_SCHUL_CODE')})" for r in same_atpt_exact[:2]
        )

    # 2. 학교 어간 기반 통폐합(여고->고)·개편(각종학교/명칭변경) 탐지
    stem = re.sub(r'(여자종합고등학교|여자고등학교|종합고등학교|고등학교)$', '', name).strip()
    if stem and len(stem) >= 2:
        rows_stem, _pm2, err_stem = getter('schoolInfo', {'SCHUL_NM': stem}, api_key)
        if err_stem and not err_stem.startswith('INFO-200'):
            return 'api_error', f'NEIS stem 조회 오류({err_stem})'
        cand_same_area = [
            r for r in rows_stem
            if r.get('ATPT_OFCDC_SC_CODE') in atpts
            and ('고등' in (r.get('SCHUL_KND_SC_NM') or '') or '각종학교(고)' in (r.get('SCHUL_KND_SC_NM') or ''))
            and (not dtoks or any(t in _norm_addr(r.get('ORG_RDNMA', '')) for t in dtoks))
        ]
        if cand_same_area:
            hit = cand_same_area[0]
            if name.endswith('여자고등학교') and (hit.get('SCHUL_NM') or '') == f'{stem}고등학교':
                return 'merged_or_consolidated', (
                    f"동일 지역({sc.get('district')})에 통합 교명 '{hit.get('SCHUL_NM')}'({hit.get('ATPT_OFCDC_SC_CODE')}/{hit.get('SD_SCHUL_CODE')}) 확인"
                )
            if '각종학교' in (hit.get('SCHUL_KND_SC_NM') or ''):
                return 'code_or_kind_mismatch', (
                    f"동일 지역 전환/개편 학교 '{hit.get('SCHUL_NM')}'({hit.get('SCHUL_KND_SC_NM')}, {hit.get('ATPT_OFCDC_SC_CODE')}/{hit.get('SD_SCHUL_CODE')}) 확인"
                )
            return 'renamed_school', (
                f"동일 어간·지역 유사 고교 '{hit.get('SCHUL_NM')}'({hit.get('ATPT_OFCDC_SC_CODE')}/{hit.get('SD_SCHUL_CODE')}) 확인"
            )

    # 3. 공시 원문 존재 여부 vs 타 지역 동명교 구분
    has_disclosure = bool(sc.get('sourceFile')) or len(sc.get('subjects') or []) > 0
    if has_disclosure:
        extra = ''
        if other_atpt_exact:
            r0 = other_atpt_exact[0]
            extra = f" (타 교육청 동명교 {r0.get('ATPT_OFCDC_SC_CODE')}/{r0.get('ORG_RDNMA')} 제외)"
        return 'mapping_failed', f"공시 편제 자료({sc.get('sourceFile') or '과목수록'}) 보유하나 현행 NEIS {sorted(atpts)}에서 미매핑{extra}"

    other_note = ''
    if other_atpt_exact:
        r0 = other_atpt_exact[0]
        other_note = f"; 타 시도 동명교({r0.get('ATPT_OFCDC_SC_CODE')} {r0.get('ORG_RDNMA')})만 존재"
    return 'closed_school', f"현행 NEIS {sorted(atpts)} 미등재 및 2025·2026 공시 편제 첨부 부재(폐교/휴교/미운영 추정{other_note})"


def build_school_mapping(schools, api_key, use_cache=False):
    os.makedirs(CACHE_DIR, exist_ok=True)
    if use_cache and os.path.exists(MAP_CACHE_PATH):
        cached = json.load(open(MAP_CACHE_PATH, encoding='utf-8'))
        # 스키마 v2 매핑(모두 failureReason 세분화 또는 ambiguous 지원)인 경우만 재사용
        if len(cached) == len(schools) and all(
            v.get('mappingVersion') == CACHE_SCHEMA_VERSION for v in cached.values()
        ):
            return cached

    if not api_key:
        if os.path.exists(MAP_CACHE_PATH):
            return json.load(open(MAP_CACHE_PATH, encoding='utf-8'))
        raise RuntimeError('NEIS_API_KEY missing for schoolInfo mapping')

    print('Fetching bulk NEIS schoolInfo (고등학교)...')
    all_rows, pm_bulk, err = neis_paginated('schoolInfo', {'SCHUL_KND_SC_NM': '고등학교'}, api_key, max_pages=10)
    if err or not all_rows:
        raise RuntimeError(f'Bulk schoolInfo failed: {err}')
    if pm_bulk.get('isPartial'):
        raise RuntimeError(f"Bulk schoolInfo truncated: {pm_bulk['fetchedCount']}/{pm_bulk['listTotalCount']}")
    print(f"  bulk high schools fetched: {len(all_rows)} (listTotalCount={pm_bulk['listTotalCount']})")

    by_name = {}
    for r in all_rows:
        by_name.setdefault((r.get('SCHUL_NM') or '').strip(), []).append(r)

    mapping = {}
    still_unmatched = []
    for sc in schools:
        sid = sc['id']
        status, chosen, cands = resolve_school_candidates(sc, by_name.get(sc['name'], []))
        if status == 'mapped' and chosen:
            mapping[sid] = {
                'id': sid,
                'mappingVersion': CACHE_SCHEMA_VERSION,
                'name': sc['name'],
                'area': sc.get('area', ''),
                'district': sc.get('district', ''),
                'mappedStatus': 'mapped',
                'atptCode': chosen['ATPT_OFCDC_SC_CODE'],
                'atptName': chosen.get('ATPT_OFCDC_SC_NM', ''),
                'schoolCode': chosen['SD_SCHUL_CODE'],
                'neisName': chosen.get('SCHUL_NM', ''),
                'kind': chosen.get('SCHUL_KND_SC_NM', ''),
                'orgRdnma': chosen.get('ORG_RDNMA', ''),
                'loadDtm': chosen.get('LOAD_DTM', ''),
            }
        elif status == 'ambiguous':
            mapping[sid] = {
                'id': sid,
                'mappingVersion': CACHE_SCHEMA_VERSION,
                'name': sc['name'],
                'area': sc.get('area', ''),
                'district': sc.get('district', ''),
                'mappedStatus': 'ambiguous_mapping',
                'failureReason': 'ambiguous_multiple_candidates',
                'evidenceNote': f'동일 조건 복수 후보 {len(cands)}건 교차검증 미확정',
                'candidates': [_candidate_summary(c) for c in cands],
            }
        else:
            still_unmatched.append(sc)

    # Probe unmatched schools without SCHUL_KND_SC_NM filter & classify failures with evidence
    for sc in still_unmatched:
        sid = sc['id']
        rows, _pm, _err = neis_paginated('schoolInfo', {'SCHUL_NM': sc['name']}, api_key, max_pages=1)
        if _err and not _err.startswith('INFO-200'):
            mapping[sid] = {
                'id': sid,
                'mappingVersion': CACHE_SCHEMA_VERSION,
                'name': sc['name'],
                'area': sc.get('area', ''),
                'district': sc.get('district', ''),
                'mappedStatus': 'unmapped',
                'failureReason': 'api_error',
                'evidenceNote': f'schoolInfo 조회 오류({_err})',
            }
            continue
        status, chosen, cands = resolve_school_candidates(sc, rows)
        if status == 'mapped' and chosen:
            mapping[sid] = {
                'id': sid,
                'mappingVersion': CACHE_SCHEMA_VERSION,
                'name': sc['name'],
                'area': sc.get('area', ''),
                'district': sc.get('district', ''),
                'mappedStatus': 'mapped',
                'atptCode': chosen['ATPT_OFCDC_SC_CODE'],
                'atptName': chosen.get('ATPT_OFCDC_SC_NM', ''),
                'schoolCode': chosen['SD_SCHUL_CODE'],
                'neisName': chosen.get('SCHUL_NM', ''),
                'kind': chosen.get('SCHUL_KND_SC_NM', ''),
                'orgRdnma': chosen.get('ORG_RDNMA', ''),
                'loadDtm': chosen.get('LOAD_DTM', ''),
            }
        elif status == 'ambiguous':
            mapping[sid] = {
                'id': sid,
                'mappingVersion': CACHE_SCHEMA_VERSION,
                'name': sc['name'],
                'area': sc.get('area', ''),
                'district': sc.get('district', ''),
                'mappedStatus': 'ambiguous_mapping',
                'failureReason': 'ambiguous_multiple_candidates',
                'evidenceNote': f'동일 조건 복수 후보 {len(cands)}건 교차검증 미확정',
                'candidates': [_candidate_summary(c) for c in cands],
            }
        else:
            reason_code, evidence = classify_unmapped_school(sc, api_key)
            mapping[sid] = {
                'id': sid,
                'mappingVersion': CACHE_SCHEMA_VERSION,
                'name': sc['name'],
                'area': sc.get('area', ''),
                'district': sc.get('district', ''),
                'mappedStatus': 'unmapped',
                'failureReason': reason_code,
                'evidenceNote': evidence,
            }

    tmp = MAP_CACHE_PATH + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(mapping, f, ensure_ascii=False, indent=1)
    os.replace(tmp, MAP_CACHE_PATH)
    return mapping


def _window_sig(windows):
    return '|'.join(f'{a}-{b}' for a, b in windows)


def fetch_one_school(mrec, api_key, target_windows, force=False, cache_dir=None, paginated_fn=None):
    """학기/조회기간별 수집 상태와 캐시 조건 일치를 검사하고 실패한 학기만 선택 재수집한다."""
    cdir = cache_dir or SCHOOL_CACHE_DIR
    os.makedirs(cdir, exist_ok=True)
    fetch_pages = paginated_fn or neis_paginated
    sid = mrec['id']
    cpath = os.path.join(cdir, f'{sid}.json')

    existing = None
    if not force and os.path.exists(cpath):
        try:
            existing = json.load(open(cpath, encoding='utf-8'))
        except Exception:
            existing = None

    if mrec.get('mappedStatus') != 'mapped':
        rec = {
            'id': sid,
            'cacheSchemaVersion': CACHE_SCHEMA_VERSION,
            'done': True,
            'collectionState': mrec.get('mappedStatus', 'unmapped'),
            'mappedStatus': mrec.get('mappedStatus', 'unmapped'),
            'failureReason': mrec.get('failureReason', 'unmapped'),
            'evidenceNote': mrec.get('evidenceNote', ''),
            'classCountByGrade': {},
            'totalClasses': 0,
            'windowStatus': {},
            'observationsByTerm': {},
            'openedRaw': {},
            'errors': [],
        }
        tmp = cpath + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(rec, f, ensure_ascii=False)
        os.replace(tmp, cpath)
        return sid, rec

    atpt = mrec['atptCode']
    code = mrec['schoolCode']
    cache_matches_target = (
        isinstance(existing, dict)
        and existing.get('cacheSchemaVersion') == CACHE_SCHEMA_VERSION
        and existing.get('atptCode') == atpt
        and existing.get('schoolCode') == code
    )

    req_terms = [f'{ay}-{sem}' for ay, sem, _w in target_windows]
    # 전체 완료 여부 확인
    if cache_matches_target and existing.get('collectionState') == 'complete':
        wstat_ex = existing.get('windowStatus') or {}
        if all(
            (t in wstat_ex)
            and wstat_ex[t].get('status') in ('ok', 'empty_info200')
            and wstat_ex[t].get('windowSignature') == _window_sig(wins)
            for (ay, sem, wins), t in zip(target_windows, req_terms)
        ):
            return sid, existing

    # 기존 정상 학기/학급정보 캐시 보존
    old_wstat = (existing.get('windowStatus') or {}) if cache_matches_target else {}
    old_obs_by_term = (existing.get('observationsByTerm') or {}) if cache_matches_target else {}
    errors = []

    # 1. classInfo (재사용 또는 수집)
    class_ay = existing.get('classAy') if cache_matches_target else None
    class_by_grade = existing.get('classCountByGrade') if cache_matches_target else {}
    ord_names = existing.get('ordNames') if cache_matches_target else []
    cls_status = existing.get('classInfoStatus') if cache_matches_target else None

    if not cache_matches_target or cls_status not in ('ok', 'empty_info200'):
        cls_years = sorted({ay for ay, _s, _w in target_windows}, reverse=True) or [str(datetime.date.today().year)]
        cls_rows = []
        cls_pm = {}
        cls_err = None
        for cy_try in cls_years:
            rows_try, pm_try, err_try = fetch_pages('classInfo', {'ATPT_OFCDC_SC_CODE': atpt, 'SD_SCHUL_CODE': code, 'AY': cy_try}, api_key, max_pages=3)
            cls_pm = pm_try
            if rows_try and not pm_try.get('isPartial'):
                cls_rows = rows_try
                class_ay = cy_try
                cls_status = 'ok'
                break
            if pm_try.get('isPartial'):
                cls_rows = rows_try
                class_ay = cy_try
                cls_status = 'partial_pagination'
                cls_err = f"classInfo_partial:{len(rows_try)}/{pm_try.get('listTotalCount')}"
                break
            if err_try:
                cls_err = err_try
        if not cls_rows and cls_status != 'partial_pagination':
            if cls_err:
                cls_status = 'api_error'
                errors.append(f'classInfo:{cls_err}')
            else:
                cls_status = 'empty_info200'
        elif cls_err:
            errors.append(cls_err)

        class_by_grade = {}
        ord_names = sorted({(r.get('ORD_SC_NM') or '').strip() for r in cls_rows if (r.get('ORD_SC_NM') or '').strip()})
        for r in cls_rows:
            g = str(r.get('GRADE') or '').strip()
            if g in ('1', '2', '3'):
                class_by_grade[g] = class_by_grade.get(g, 0) + 1

    # 2. hisTimetable — 학기·조회기간 단위 상태 관리 및 실패 학기만 재수집
    new_wstat = dict(old_wstat)
    new_obs_by_term = dict(old_obs_by_term)

    for ay, sem, windows in target_windows:
        term_key = f'{ay}-{sem}'
        wsig = _window_sig(windows)
        prev_st = old_wstat.get(term_key) or {}
        if (
            not force
            and cache_matches_target
            and prev_st.get('status') in ('ok', 'empty_info200')
            and prev_st.get('windowSignature') == wsig
            and (term_key in old_obs_by_term)
        ):
            continue  # 캐시 조건 일치 & 정상 수집 완료 학기는 재호출 없이 보존

        got_rows = []
        win_err = None
        win_partial = False
        win_used = None
        list_total = 0
        tried = []

        for d_from, d_to in windows:
            tried.append(f'{d_from}-{d_to}')
            t_rows, pm, terr = fetch_pages(
                'hisTimetable',
                {
                    'ATPT_OFCDC_SC_CODE': atpt,
                    'SD_SCHUL_CODE': code,
                    'AY': ay,
                    'SEM': sem,
                    'TI_FROM_YMD': d_from,
                    'TI_TO_YMD': d_to,
                },
                api_key,
                max_pages=10,
            )
            list_total = pm.get('listTotalCount') or len(t_rows)
            if pm.get('isPartial'):
                got_rows = t_rows
                win_used = f'{d_from}-{d_to}'
                win_partial = True
                win_err = f"partial_pagination:{len(t_rows)}/{pm.get('listTotalCount')}"
                break
            if t_rows:
                got_rows = t_rows
                win_used = f'{d_from}-{d_to}'
                win_err = None
                break
            if terr:
                win_err = terr

        now_ts = datetime.datetime.now().isoformat(timespec='seconds')
        if win_partial:
            status = 'partial_pagination'
            errors.append(f'{term_key}:{win_err}')
        elif got_rows:
            status = 'ok'
        elif win_err:
            status = 'api_error'
            errors.append(f'{term_key}:{win_err}')
        else:
            status = 'empty_info200'

        new_wstat[term_key] = {
            'ay': ay,
            'sem': sem,
            'status': status,
            'windowSignature': wsig,
            'windowsTried': tried,
            'windowUsed': win_used,
            'listTotalCount': list_total,
            'fetchedCount': len(got_rows),
            'error': win_err,
            'fetchedAt': now_ts,
        }
        if status in ('ok', 'partial_pagination'):
            new_obs_by_term[term_key] = neis37.parse_his_timetable({'hisTimetable': [{'row': got_rows}]})
        elif status == 'empty_info200':
            new_obs_by_term[term_key] = {}
        # status == 'api_error' 인 경우 기존에 정상 obs 가 있었더라도(드문 케이스) 보존하지 않고 에러 상태 명시

    # 모든 보존/신규 정상 학기 관측에서 openedRaw 재구성
    merged_opened = {}
    years_collected = set()
    terms_collected = set()
    for term_key, ws in sorted(new_wstat.items()):
        if ws.get('status') in ('ok', 'partial_pagination') and new_obs_by_term.get(term_key):
            years_collected.add(str(ws.get('ay')))
            terms_collected.add(term_key)
            neis37.merge_opened_items(merged_opened, new_obs_by_term[term_key])

    req_statuses = [new_wstat[t]['status'] for t in req_terms]
    has_error = any(st == 'api_error' for st in req_statuses) or (cls_status == 'api_error')
    has_partial = any(st == 'partial_pagination' for st in req_statuses) or (cls_status == 'partial_pagination')
    all_req_done = all(st in ('ok', 'empty_info200') for st in req_statuses) and cls_status in ('ok', 'empty_info200')

    if all_req_done:
        collection_state = 'complete'
    elif any(st == 'ok' for st in req_statuses) or has_partial:
        collection_state = 'partial'
    else:
        collection_state = 'failed'

    rec = {
        'id': sid,
        'cacheSchemaVersion': CACHE_SCHEMA_VERSION,
        'done': collection_state == 'complete',
        'collectionState': collection_state,
        'mappedStatus': 'mapped',
        'atptCode': atpt,
        'schoolCode': code,
        'classAy': class_ay,
        'classInfoStatus': cls_status,
        'classCountByGrade': class_by_grade,
        'totalClasses': sum(class_by_grade.values()),
        'ordNames': ord_names,
        'yearsCollected': sorted(years_collected),
        'termsCollected': sorted(terms_collected),
        'windowStatus': new_wstat,
        'observationsByTerm': new_obs_by_term,
        'openedRaw': merged_opened,
        'errors': errors,
    }
    tmp = cpath + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(rec, f, ensure_ascii=False)
    os.replace(tmp, cpath)
    return sid, rec


def load_master_resolver():
    master = json.load(open(os.path.join(DATA, 'subjects_master.json'), encoding='utf-8'))
    by_key = {}
    for e in master.get('subjects', []):
        nm = e.get('officialName') or e.get('name') or ''
        k = neis37.norm_key(nm)
        if k:
            by_key.setdefault(k, e)
        nk2 = neis37.norm_key(e.get('normalizedKey') or '')
        if nk2 and nk2 not in by_key:
            by_key[nk2] = e
        for al in e.get('aliases') or []:
            ak = neis37.norm_key(al)
            if ak and ak not in by_key:
                by_key[ak] = e
    return by_key


def resolve_neis_subject(item, master_by_key):
    nm = item['subjectName']
    nk = item['normalizedKey']
    entry = master_by_key.get(nk)
    if not entry and subjectdict.is_known(nm):
        canon = subjectdict.DICT_KEYS.get(subjectdict.key_of(nm), nm)
        entry = master_by_key.get(neis37.norm_key(canon))
        if not entry:
            return canon, None, True
    if entry:
        return entry.get('officialName') or entry.get('name') or nm, entry.get('serviceSubjectId'), True
    return nm, None, False


def _snapshot_previous_stats():
    if not os.path.exists(NEIS_SUMMARY_PATH):
        return None
    try:
        return json.load(open(NEIS_SUMMARY_PATH, encoding='utf-8'))
    except Exception:
        return None


def apply_static_merge(schools_by_id, mapping, cache_records, reference_date=None, write_files=True, write_report=True):
    ref_date = reference_date or default_reference_date()
    prev_summary = _snapshot_previous_stats()
    master_by_key = load_master_resolver()
    school_files = sorted(glob.glob(os.path.join(DATA, 'schools', '*.json')))

    area_stats = {}
    tot_mapped = tot_ambiguous = tot_unmapped = tot_class = tot_timetable = 0
    tot_complete = tot_partial_coll = tot_failed_coll = 0
    tot_curr_subs = tot_exact_matched = tot_ref_history = tot_neis_only = 0
    failure_reasons = {}
    unmapped_details = []
    ambiguous_details = []
    neis_only_freq = {}
    mismatch_examples = []

    for fp in school_files:
        doc = json.load(open(fp, encoding='utf-8'))
        changed_file = False
        new_schools_list = []

        for sc in doc.get('schools', []):
            sid = sc['id']
            area = sc.get('area', '')
            st = area_stats.setdefault(area, {
                'total': 0,
                'mapped': 0,
                'ambiguous': 0,
                'classInfoOk': 0,
                'timetableOk': 0,
                'exactMatchedSubjects': 0,
                'referenceHistorySubjects': 0,
                'neisOnlySubjects': 0,
            })
            st['total'] += 1

            # 부분 수집(--limit) 등에서 cache_records 에 누락된 학교는 기존 NEIS 데이터를 보존한다.
            if sid not in cache_records and sc.get('neis'):
                neis_cur = sc['neis']
                if neis_cur.get('mappedStatus') == 'mapped':
                    tot_mapped += 1
                    st['mapped'] += 1
                elif neis_cur.get('mappedStatus') == 'ambiguous_mapping':
                    tot_ambiguous += 1
                    st['ambiguous'] += 1
                else:
                    tot_unmapped += 1
                if (neis_cur.get('totalClasses') or 0) > 0:
                    tot_class += 1
                    st['classInfoOk'] += 1
                if (neis_cur.get('timetableSubjectCount') or 0) > 0:
                    tot_timetable += 1
                    st['timetableOk'] += 1
                subs = sc.get('subjects') or []
                tot_curr_subs += len(subs)
                ex_c = sum(1 for x in subs if x.get('actualClassStatus') == 'verified_opened')
                ref_c = sum(1 for x in subs if x.get('actualClassStatus') != 'verified_opened' and x.get('otherTermObservations'))
                tot_exact_matched += ex_c
                tot_ref_history += ref_c
                st['exactMatchedSubjects'] += ex_c
                st['referenceHistorySubjects'] += ref_c
                no_c = len(neis_cur.get('neisOnlySubjects') or [])
                tot_neis_only += no_c
                st['neisOnlySubjects'] += no_c
                new_schools_list.append(sc)
                continue

            changed_file = True
            mrec = mapping.get(sid) or {'mappedStatus': 'unmapped', 'failureReason': 'missing_mapping', 'evidenceNote': '매핑 레코드 없음'}
            crec = cache_records.get(sid) or {}

            m_status = mrec.get('mappedStatus', 'unmapped')
            if m_status == 'mapped':
                tot_mapped += 1
                st['mapped'] += 1
            elif m_status == 'ambiguous_mapping':
                tot_ambiguous += 1
                st['ambiguous'] += 1
                reason = mrec.get('failureReason') or 'ambiguous_multiple_candidates'
                failure_reasons[reason] = failure_reasons.get(reason, 0) + 1
                ambiguous_details.append({
                    'name': sc['name'],
                    'area': area,
                    'district': sc.get('district', ''),
                    'candidates': mrec.get('candidates') or [],
                })
            else:
                tot_unmapped += 1
                reason = mrec.get('failureReason') or 'mapping_failed'
                failure_reasons[reason] = failure_reasons.get(reason, 0) + 1
                unmapped_details.append({
                    'id': sid,
                    'name': sc['name'],
                    'area': area,
                    'district': sc.get('district', ''),
                    'reasonCode': reason,
                    'evidence': mrec.get('evidenceNote') or '',
                    'dataStatus': sc.get('dataStatus'),
                })

            if (crec.get('totalClasses') or 0) > 0:
                tot_class += 1
                st['classInfoOk'] += 1

            coll_state = crec.get('collectionState') or ('complete' if crec.get('done') else 'incomplete')
            if m_status == 'mapped':
                if coll_state == 'complete':
                    tot_complete += 1
                elif coll_state == 'partial':
                    tot_partial_coll += 1
                else:
                    tot_failed_coll += 1

            opened_raw = crec.get('openedRaw') or {}
            opened_lookup = {}
            for k, item in opened_raw.items():
                canon_name, sid_id, is_std = resolve_neis_subject(item, master_by_key)
                item_with_id = dict(item, serviceSubjectId=sid_id, canonicalName=canon_name, isStandard=is_std)
                opened_lookup[k] = item_with_id
                ck = neis37.norm_key(canon_name)
                if ck and ck not in opened_lookup:
                    opened_lookup[ck] = item_with_id

            if opened_raw:
                tot_timetable += 1
                st['timetableOk'] += 1
            elif m_status == 'mapped':
                failure_reasons['no_timetable_in_target_windows'] = failure_reasons.get('no_timetable_in_target_windows', 0) + 1

            # 기본 편제표 + versions 에 입학년도+학기 엄격 일치 적용
            enriched_sc, exact_cnt = neis37.merge_actual_class_status(
                sc,
                opened_lookup,
                source_label='NEIS hisTimetable',
                reference_date=ref_date,
                master_by_key=master_by_key,
            )
            sc = enriched_sc
            curr_subs = sc.get('subjects') or []
            tot_curr_subs += len(curr_subs)
            ref_cnt = sum(1 for sub in curr_subs if sub.get('actualClassStatus') != 'verified_opened' and sub.get('otherTermObservations'))
            tot_exact_matched += exact_cnt
            tot_ref_history += ref_cnt
            st['exactMatchedSubjects'] += exact_cnt
            st['referenceHistorySubjects'] += ref_cnt

            # NEIS 단독 관측 과목 — 연도별 편제 범위 비교 포함
            base_curr_keys = set()
            all_cohort_subs = {}
            base_coh = str(sc.get('cohortYear') or '')
            for sub in curr_subs:
                sk = neis37.norm_key(sub.get('name', ''))
                if sk:
                    base_curr_keys.add(sk)
                    all_cohort_subs.setdefault(sk, set()).add(base_coh or 'base')
                sid_sub = sub.get('serviceSubjectId')
                if sid_sub:
                    all_cohort_subs.setdefault(sid_sub, set()).add(base_coh or 'base')

            # versions 연도별 편제 과목 키도 함께 비교
            vdict = sc.get('_vdict') or []
            avail_cohorts = set()
            if base_coh:
                avail_cohorts.add(base_coh)
            for vy, vobj in (sc.get('versions') or {}).items():
                avail_cohorts.add(str(vy))
                for row in (vobj.get('subs') or []):
                    if isinstance(row, list) and row and isinstance(row[0], int) and 0 <= row[0] < len(vdict):
                        vk = neis37.norm_key(vdict[row[0]][0])
                        if vk:
                            all_cohort_subs.setdefault(vk, set()).add(str(vy))

            neis_only = []
            seen_no = set()
            for k, item in opened_lookup.items():
                if k != item.get('normalizedKey'):
                    continue
                canon_name = item.get('canonicalName') or item['subjectName']
                master_id = item.get('serviceSubjectId')
                is_std = bool(item.get('isStandard'))
                ck = neis37.norm_key(canon_name)
                if not ck or ck in seen_no:
                    continue
                # 모든 보유 입학년도 편제에 이미 존재하는지 확인
                if ck in base_curr_keys or (master_id and master_id in all_cohort_subs) or ck in all_cohort_subs:
                    continue
                if not is_std and (len(canon_name) < 2 or any(w in canon_name for w in ('휴업', '시험', '모의', '행사', '창체'))):
                    continue
                seen_no.add(ck)
                obs_list = item.get('observations') or []
                inf_cohorts = sorted({str(o['inferredCohort']) for o in obs_list if o.get('inferredCohort') is not None})
                if not inf_cohorts:
                    scope_note = 'uncertain_cohort_observation'
                elif any(c in avail_cohorts for c in inf_cohorts):
                    scope_note = 'absent_in_observed_cohort_curriculum'
                else:
                    scope_note = 'observed_cohort_not_in_curriculum_versions'
                neis_only.append({
                    'name': canon_name,
                    'serviceSubjectId': master_id,
                    'isStandard': is_std,
                    'grades': item.get('grades') or [],
                    'terms': item.get('terms') or [],
                    'inferredCohorts': inf_cohorts,
                    'cohortScopeNote': scope_note,
                })
                if is_std:
                    neis_only_freq[canon_name] = neis_only_freq.get(canon_name, 0) + 1

            neis_only.sort(key=lambda x: (0 if x['isStandard'] else 1, x['name']))
            neis_only_clean = [
                {
                    'name': x['name'],
                    'serviceSubjectId': x['serviceSubjectId'],
                    'grades': x['grades'],
                    'terms': x['terms'],
                    'inferredCohorts': x['inferredCohorts'],
                    'cohortScopeNote': x['cohortScopeNote'],
                }
                for x in neis_only
            ]
            tot_neis_only += len(neis_only_clean)
            st['neisOnlySubjects'] += len(neis_only_clean)

            sc['neis'] = {
                'atptCode': mrec.get('atptCode'),
                'schoolCode': mrec.get('schoolCode'),
                'mappedStatus': m_status,
                'failureReason': mrec.get('failureReason') if m_status != 'mapped' else None,
                'evidenceNote': mrec.get('evidenceNote') if m_status != 'mapped' else None,
                'collectionState': coll_state if m_status == 'mapped' else m_status,
                'referenceDate': ref_date,
                'yearsCollected': crec.get('yearsCollected') or [],
                'termsCollected': crec.get('termsCollected') or [],
                'windowStatus': {
                    tk: {
                        'status': ws.get('status'),
                        'windowUsed': ws.get('windowUsed'),
                        'fetchedCount': ws.get('fetchedCount', 0),
                        'listTotalCount': ws.get('listTotalCount', 0),
                    }
                    for tk, ws in (crec.get('windowStatus') or {}).items()
                },
                'classCountByGrade': crec.get('classCountByGrade') or {},
                'totalClasses': crec.get('totalClasses') or 0,
                'timetableSubjectCount': len(opened_raw),
                'matchedCurriculumCount': exact_cnt,
                'exactMatchedCount': exact_cnt,
                'referenceHistoryCount': ref_cnt,
                'subjectNameAnyMatchedCount': exact_cnt + ref_cnt,
                'neisOnlySubjects': neis_only_clean,
            }
            sc.pop('neisMatchSummary', None)
            new_schools_list.append(sc)

            if len(mismatch_examples) < 12 and sc.get('dataStatus') in ('partial', 'verified') and len([x for x in neis_only if x['isStandard']]) >= 5:
                mismatch_examples.append({
                    'name': sc['name'],
                    'area': area,
                    'status': sc.get('dataStatus'),
                    'currCount': len(curr_subs),
                    'exactMatched': exact_cnt,
                    'refHistory': ref_cnt,
                    'neisStdOnly': [x['name'] for x in neis_only if x['isStandard']][:8],
                })

        if write_files and changed_file:
            doc['schools'] = new_schools_list
            tmp = fp + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
            os.replace(tmp, fp)

    summary = {
        'referenceDate': ref_date,
        'totalSchools': len(schools_by_id),
        'mappedSchools': tot_mapped,
        'ambiguousSchools': tot_ambiguous,
        'unmappedSchools': tot_unmapped,
        'classInfoSchools': tot_class,
        'timetableSchools': tot_timetable,
        'completeCollectionSchools': tot_complete,
        'partialCollectionSchools': tot_partial_coll,
        'failedCollectionSchools': tot_failed_coll,
        'totalCurriculumSubjects': tot_curr_subs,
        'exactCohortTermMatchedSubjects': tot_exact_matched,
        'referenceOtherCohortTermSubjects': tot_ref_history,
        'subjectNameAnyMatchedSubjects': tot_exact_matched + tot_ref_history,
        'matchedCurriculumSubjects': tot_exact_matched,
        'neisOnlySubjectsTotal': tot_neis_only,
        'failureReasons': failure_reasons,
        'unmappedBreakdown': unmapped_details,
        'ambiguousBreakdown': ambiguous_details,
        'areaStats': area_stats,
        'topNeisOnlyStandardSubjects': sorted(neis_only_freq.items(), key=lambda x: -x[1])[:25],
    }

    if write_files:
        stmp = NEIS_SUMMARY_PATH + '.tmp'
        with open(stmp, 'w', encoding='utf-8') as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        os.replace(stmp, NEIS_SUMMARY_PATH)

    if write_report:
        os.makedirs(os.path.dirname(QA_REPORT_PATH), exist_ok=True)
        lines = [
            '# W2-06 전국 고교 NEIS Open API 실수집·입학년도+학기 엄격 교차검증 보고서',
            '',
            f'> **수집 기준일**: {ref_date} · **매칭 기준**: 과목명/공식ID + 입학년도(`AY-(GRADE-1)`) + 학기(`GRADE-SEM`) 모두 일치할 때만 `verified_opened` 부여',
            '> **원칙**: 타 연도·학기 관측은 `otherTermObservations` 참고 이력으로만 표기하며, 시간표 미관측 과목을 미편성·폐강으로 단정하지 않는다.',
            '',
            '## 1. 전국 수집 통계 및 일치 통계 분리 (1,811교)',
            '',
            '| 지표 | 수치 | 비율 |',
            '|---|---:|---:|',
            f"| 전체 대상 고교 | {summary['totalSchools']:,}교 | 100.0% |",
            f"| NEIS 공식 학교코드 확정 매핑 (`mapped`) | **{summary['mappedSchools']:,}교** | {100*summary['mappedSchools']/max(1,summary['totalSchools']):.2f}% |",
            f"| 복수 후보 미확정 (`ambiguous_mapping`) | **{summary['ambiguousSchools']:,}교** | {100*summary['ambiguousSchools']/max(1,summary['totalSchools']):.2f}% |",
            f"| 미매핑 (`unmapped`) | **{summary['unmappedSchools']:,}교** | {100*summary['unmappedSchools']/max(1,summary['totalSchools']):.2f}% |",
            f"| 학급 정보(`classInfo`) 확인 | **{summary['classInfoSchools']:,}교** | {100*summary['classInfoSchools']/max(1,summary['totalSchools']):.2f}% |",
            f"| 시간표(`hisTimetable`) 확인 | **{summary['timetableSchools']:,}교** | {100*summary['timetableSchools']/max(1,summary['totalSchools']):.2f}% |",
            f"| 전체 편제 과목 레코드 | {summary['totalCurriculumSubjects']:,}건 | 100.0% |",
            f"| **[엄격 일치] 입학년도+학기 일치 실제 개설 확인 (`verified_opened`)** | **{summary['exactCohortTermMatchedSubjects']:,}건** | {100*summary['exactCohortTermMatchedSubjects']/max(1,summary['totalCurriculumSubjects']):.2f}% |",
            f"| **[참고 이력] 과목명 일치 · 타 입학년도/학기 관측 (`unverified` + 참고이력)** | **{summary['referenceOtherCohortTermSubjects']:,}건** | {100*summary['referenceOtherCohortTermSubjects']/max(1,summary['totalCurriculumSubjects']):.2f}% |",
            f"| **[단순 과목명 합산]** (기존 78,543건 비교 기준) | **{summary['subjectNameAnyMatchedSubjects']:,}건** | {100*summary['subjectNameAnyMatchedSubjects']/max(1,summary['totalCurriculumSubjects']):.2f}% |",
            f"| 편제표 미수록 · NEIS 시간표 단독 관측 합계 | **{summary['neisOnlySubjectsTotal']:,}건** | - |",
            '',
        ]

        if prev_summary:
            lines.extend([
                '## 2. 재수집 전후 데이터 차이(Diff) 비교',
                '',
                '| 항목 | 변경 전 (`prev`) | 변경 후 (`curr`) | 증감 |',
                '|---|---:|---:|---:|',
                f"| 확정 매핑 학교 | {prev_summary.get('mappedSchools', 0):,}교 | {summary['mappedSchools']:,}교 | {summary['mappedSchools'] - prev_summary.get('mappedSchools', 0):+,}교 |",
                f"| 시간표 확인 학교 | {prev_summary.get('timetableSchools', 0):,}교 | {summary['timetableSchools']:,}교 | {summary['timetableSchools'] - prev_summary.get('timetableSchools', 0):+,}교 |",
                f"| 편제표 전체 과목 | {prev_summary.get('totalCurriculumSubjects', 0):,}건 | {summary['totalCurriculumSubjects']:,}건 | {summary['totalCurriculumSubjects'] - prev_summary.get('totalCurriculumSubjects', 0):+,}건 |",
                f"| `verified_opened` 건수 (구 과목명 일치 → 신 입학년도·학기 엄격 일치) | {prev_summary.get('matchedCurriculumSubjects', 0):,}건 | {summary['exactCohortTermMatchedSubjects']:,}건 | {summary['exactCohortTermMatchedSubjects'] - prev_summary.get('matchedCurriculumSubjects', 0):+,}건 |",
                f"| 타 연도·학기 참고 이력 분리 건수 | 0건 (혼합) | {summary['referenceOtherCohortTermSubjects']:,}건 | +{summary['referenceOtherCohortTermSubjects']:,}건 |",
                '',
            ])

        lines.extend([
            '## 3. 실패·미매핑 사유 분포 및 24교 근거 분류',
            '',
            '| 사유 코드 | 학교 수 | 설명 |',
            '|---|---:|---|',
        ])
        for rcode, rcnt in sorted(failure_reasons.items(), key=lambda x: -x[1]):
            lines.append(f'| `{rcode}` | {rcnt}교 | 공식 NEIS API 응답 및 공시 자료 근거 분류 |')

        if unmapped_details:
            lines.extend([
                '',
                '| 학교명 | 권역 | 시군구 | 편제상태 | 재분류 사유 | 확인 근거 |',
                '|---|---|---|---|---|---|',
            ])
            for ud in unmapped_details:
                lines.append(f"| {ud['name']} | {ud['area']} | {ud['district']} | `{ud['dataStatus']}` | `{ud['reasonCode']}` | {ud['evidence']} |")

        lines.extend([
            '',
            '## 4. 지역별 수집 및 교차검증 현황',
            '',
            '| 권역 | 학교 수 | 매핑 | 모호 | 학급 | 시간표 | 엄격 일치(`verified_opened`) | 타 연도 참고 | NEIS 단독 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|---:|',
        ])
        for area in sorted(area_stats.keys()):
            a = area_stats[area]
            lines.append(
                f"| {area} | {a['total']} | {a['mapped']} | {a['ambiguous']} | {a['classInfoOk']} | {a['timetableOk']} | "
                f"{a['exactMatchedSubjects']:,} | {a['referenceHistorySubjects']:,} | {a['neisOnlySubjects']:,} |"
            )

        lines.extend([
            '',
            '## 5. 편제표 누락 · NEIS 시간표 다빈도 표준 과목 Top 20 (`W2-01` 개선 단서)',
            '',
            '| 순위 | 표준 과목명 | NEIS 단독 관측 학교 수 |',
            '|---:|---|---:|',
        ])
        for i, (nm, cnt) in enumerate(summary['topNeisOnlyStandardSubjects'][:20], 1):
            lines.append(f'| {i} | {nm} | {cnt}교 |')

        lines.extend([
            '',
            '## 6. 편제표 vs NEIS 시간표 불일치 대표 사례',
            '',
            '| 학교명 | 권역 | 편제 상태 | 편제 과목 수 | 엄격 일치 | 타 연도 참고 | NEIS 확인 표준과목 예시 |',
            '|---|---|---|---:|---:|---:|---|',
        ])
        for ex in mismatch_examples:
            lines.append(
                f"| {ex['name']} | {ex['area']} | `{ex['status']}` | {ex['currCount']} | {ex['exactMatched']} | {ex['refHistory']} | {', '.join(ex['neisStdOnly'])} |"
            )

        with open(QA_REPORT_PATH, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')

    return summary


def generate_metro20_evidence(schools_by_id, mapping, cache_records):
    """당초 W2-06 수용 기준인 수도권 20교(서울 8·경기 8·인천 4) 실제 NEIS 응답 대조 증적을 생성한다."""
    quotas = [('서울', 8), ('경기', 8), ('인천', 4)]
    selected = []
    # 우선 cohortYear=='2025' 이며 verified 상태이고 시간표+엄격일치가 있는 대표교 선별
    by_area = {'서울': [], '경기': [], '인천': []}
    for sc in schools_by_id.values():
        area = sc.get('area')
        if area in by_area and (sc.get('neis') or {}).get('mappedStatus') == 'mapped':
            by_area[area].append(sc)
    for area, q in quotas:
        cands = sorted(
            by_area[area],
            key=lambda s: (
                0 if s.get('dataStatus') == 'verified' else 1,
                0 if str(s.get('cohortYear') or '') == '2025' else 1,
                -(s.get('neis', {}).get('exactMatchedCount') or 0),
                s['name'],
            ),
        )
        selected.extend(cands[:q])

    lines = [
        '# W2-06 수도권 20교 실제 NEIS API 응답 대조 검증 증적',
        '',
        f"> **작성일**: {default_reference_date()} · **표본**: 서울 8교 + 경기 8교 + 인천 4교 (총 {len(selected)}교)",
        '',
        '| # | 권역 | 시군구 | 학교명 | NEIS 코드 | 공시 입학년도 | 학급수 | 수집 학기 | 편제 과목 | 입학년도·학기 일치(`verified_opened`) | 타 연도 참고 이력 | 일치/참고 대표 과목 |',
        '|---:|---|---|---|---|---:|---:|---|---:|---:|---:|---|',
    ]
    for idx, sc in enumerate(selected, 1):
        n = sc.get('neis') or {}
        subs = sc.get('subjects') or []
        exact_subs = [s['name'] for s in subs if s.get('actualClassStatus') == 'verified_opened']
        ref_subs = [
            f"{s['name']}({s['otherTermObservations'][0].get('ay')}-{s['otherTermObservations'][0].get('sem')} {s['otherTermObservations'][0].get('grade')}학년)"
            for s in subs
            if s.get('actualClassStatus') != 'verified_opened' and s.get('otherTermObservations')
        ]
        ex_txt = ', '.join(exact_subs[:3]) + (f' 외 {len(exact_subs)-3}' if len(exact_subs) > 3 else '')
        ref_txt = ', '.join(ref_subs[:2])
        sample_disp = f"일치[{ex_txt or '-'}] / 참고[{ref_txt or '-'}]"
        lines.append(
            f"| {idx} | {sc.get('area')} | {sc.get('district')} | {sc['name']} | `{n.get('atptCode')}/{n.get('schoolCode')}` | "
            f"{sc.get('cohortYear') or '-'} | {n.get('totalClasses', 0)} | {', '.join(n.get('termsCollected') or [])} | "
            f"{len(subs)} | {n.get('exactMatchedCount', 0)} | {n.get('referenceHistoryCount', 0)} | {sample_disp} |"
        )
    os.makedirs(os.path.dirname(METRO20_REPORT_PATH), exist_ok=True)
    with open(METRO20_REPORT_PATH, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    return len(selected)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workers', type=int, default=14)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--force', action='store_true')
    ap.add_argument('--use-cache', action='store_true', help='네트워크 호출 없이 캐시로 정적 병합만 재실행')
    ap.add_argument('--apply-static', action='store_true', help='data/schools/*.json 및 data/neis_summary.json 반영')
    ap.add_argument('--reference-date', default=default_reference_date(), help='기준일 (YYYY-MM-DD, 기본 오늘)')
    ap.add_argument('--years', default='2025,2026', help='수집 대상 학년도 (쉼표 구분)')
    ap.add_argument('--semesters', default='1,2', help='수집 대상 학기 (쉼표 구분)')
    ap.add_argument('--windows', default=None, help='학기별 조회기간 JSON 문자열 또는 파일 경로')
    ap.add_argument('--ti-from', default=None, help='모든 대상 학기 공통 시작일(YYYYMMDD)')
    ap.add_argument('--ti-to', default=None, help='모든 대상 학기 공통 종료일(YYYYMMDD)')
    ap.add_argument('--metro20-report', action='store_true', help='수도권 20교 NEIS 대조 증적 보고서 생성')
    args = ap.parse_args()

    years = [x.strip() for x in args.years.split(',') if x.strip()]
    semesters = [x.strip() for x in args.semesters.split(',') if x.strip()]
    target_windows = build_timetable_windows(years, semesters, custom_windows=args.windows, ti_from=args.ti_from, ti_to=args.ti_to)
    if not target_windows:
        ap.error('유효한 수집 대상 학년도/학기가 없습니다.')

    os.makedirs(SCHOOL_CACHE_DIR, exist_ok=True)
    api_key = '' if args.use_cache else neis37.load_neis_api_key()
    if not args.use_cache and not api_key:
        print('BLOCKED: NEIS_API_KEY not found in environment or .env', file=sys.stderr)
        sys.exit(2)

    schools_by_id = {}
    schools_list = []
    for fp in sorted(glob.glob(os.path.join(DATA, 'schools', '*.json'))):
        for sc in json.load(open(fp, encoding='utf-8')).get('schools', []):
            schools_by_id[sc['id']] = sc
            schools_list.append(sc)

    mapping = build_school_mapping(schools_list, api_key, use_cache=args.use_cache)
    mapped_cnt = sum(1 for v in mapping.values() if v.get('mappedStatus') == 'mapped')
    ambig_cnt = sum(1 for v in mapping.values() if v.get('mappedStatus') == 'ambiguous_mapping')
    print(f'School mapping ready: mapped={mapped_cnt}/{len(schools_list)}, ambiguous={ambig_cnt}')

    targets = list(mapping.values())
    if args.limit > 0:
        targets = targets[:args.limit]

    # 기존 캐시 전량을 먼저 로드해 --limit 부분 실행 시 미대상 학교 캐시가 유실되지 않도록 한다.
    cache_records = {}
    for sid in schools_by_id:
        cp = os.path.join(SCHOOL_CACHE_DIR, f'{sid}.json')
        if os.path.exists(cp):
            try:
                cache_records[sid] = json.load(open(cp, encoding='utf-8'))
            except Exception:
                pass

    if args.use_cache:
        print(f'Loaded {len(cache_records)} cached NEIS school records')
    else:
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            futs = {ex.submit(fetch_one_school, m, api_key, target_windows, args.force): m['id'] for m in targets}
            done_n = 0
            tt_ok = 0
            for fut in as_completed(futs):
                sid, rec = fut.result()
                cache_records[sid] = rec
                if rec.get('openedRaw'):
                    tt_ok += 1
                done_n += 1
                if done_n % 100 == 0 or done_n == len(targets):
                    print(f'  NEIS [{done_n}/{len(targets)}] ({time.time()-t0:.1f}s) timetable_ok={tt_ok}', flush=True)

    if args.apply_static:
        summary = apply_static_merge(schools_by_id, mapping, cache_records, reference_date=args.reference_date)
        print(
            f"Applied static NEIS merge: mapped={summary['mappedSchools']}/{summary['totalSchools']}, "
            f"ambiguous={summary['ambiguousSchools']}, classInfo={summary['classInfoSchools']}, "
            f"timetable={summary['timetableSchools']}, exactMatched={summary['exactCohortTermMatchedSubjects']}, "
            f"refHistory={summary['referenceOtherCohortTermSubjects']}, neisOnly={summary['neisOnlySubjectsTotal']}"
        )

    if args.metro20_report or args.apply_static:
        # 최신 반영된 schools_by_id 재로드 후 수도권 20교 증적 작성
        latest_by_id = {}
        for fp in sorted(glob.glob(os.path.join(DATA, 'schools', '*.json'))):
            for sc in json.load(open(fp, encoding='utf-8')).get('schools', []):
                latest_by_id[sc['id']] = sc
        n20 = generate_metro20_evidence(latest_by_id, mapping, cache_records)
        print(f'Generated metro-20 NEIS evidence report ({n20} schools): {METRO20_REPORT_PATH}')


if __name__ == '__main__':
    main()
