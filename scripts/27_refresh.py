#!/usr/bin/env python3
"""Phase 4 / W6-03 — 연간 공시 데이터 갱신 배치 (신규 공시 감지 -> 파싱 -> diff 리포트 -> 승인 기반 반영).

규칙:
  - --year 인자와 실제 학교알리미 공시 조회 파라미터(JG_YEAR/JG_YEAR2/CHOSEN_JG_YEAR/PRE_JG_YEAR)를 일치시킨다(하드코딩 금지).
  - 공시년도(disclosureYear), 고교 입학년도(cohortYear), 실제 수강 학년도(academicYear), 대입학년도(admissionYear) 4개 축을 독립 관리한다.
  - 신규 공시가 없거나 수집 실패/원문 미확인/미발표(2027 등)인 경우 기존 데이터와 1,811교 영구 UUID를 절대 삭제하지 않는다.
  - 기본 모드는 --dry-run 이며, --apply 는 --data-dir 사본 검증 또는 관리자 명시적 승인 후에만 실행한다.
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
BUILD = os.path.join(BASE, 'build')
DATA = os.path.join(BASE, 'data')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ['PATH'] = '/workspace/.local/bin:' + os.environ.get('PATH', '')

AREA_ORDER = ['서울', '부산', '대구', '인천', '전남광주', '대전', '울산', '세종',
              '경기', '강원', '충북', '충남', '전북', '경북', '경남', '제주']


def build_student_params(disclosure_year):
    y = str(disclosure_year)
    return {
        'GS_HANGMOK_CD': '01', 'GS_HANGMOK_NO': '3-가-1', 'GS_HANGMOK_NM': '학교 현황',
        'GS_BURYU_CD': 'JG010', 'JG_BURYU_CD': 'JG030', 'JG_HANGMOK_CD': '62', 'JG_GUBUN': '1',
        'GS_TYPE': 'Y', 'JG_YEAR': y, 'JG_YEAR2': y,
        'CHOSEN_JG_YEAR': y, 'PRE_JG_YEAR': y,
    }


def build_curr_params(disclosure_year):
    y = str(disclosure_year)
    return {
        'GS_HANGMOK_CD': '14', 'GS_HANGMOK_NO': '2-가',
        'GS_HANGMOK_NM': '학교교육과정 편성ㆍ운영 및 평가에 관한 사항',
        'GS_BURYU_CD': 'JG100', 'JG_BURYU_CD': 'JG020', 'JG_HANGMOK_CD': '05', 'JG_GUBUN': '1',
        'GS_TYPE': 'Y', 'JG_YEAR': y, 'JG_YEAR2': y,
        'CHOSEN_JG_YEAR': y, 'PRE_JG_YEAR': y,
    }


def build_download_params(school_id, file_seq, disclosure_year):
    return {
        'SHL_IDF_CD': school_id,
        'JG_BURYU_CD': 'JG020',
        'JG_HANGMOK_CD': '05',
        'JG_GUBUN': '1',
        'JG_YEAR': str(disclosure_year),
        'JG_CHASU': '1',
        'USE_YN': 'Y',
        'FILE_SEQ': file_seq,
    }


def build_year_axes(disclosure_year, cohort_year=None, neis_years=None):
    cy_str = str(cohort_year) if cohort_year else None
    adm_year = (int(cy_str) + 3) if (cy_str and cy_str.isdigit()) else None
    return {
        'disclosureYear': str(disclosure_year),
        'cohortYear': cy_str,
        'academicYears': sorted({str(y) for y in (neis_years or [disclosure_year])}),
        'admissionYear': str(adm_year) if adm_year else None,
    }


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def paths_for(year):
    d = os.path.join(BUILD, 'yearly', str(year))
    os.makedirs(os.path.join(d, 'files'), exist_ok=True)
    return d


def published_data(data_dir=None):
    """배포 중(또는 --data-dir 사본)인 schools/{sido}.json 을 학교 id 로 펼친다."""
    data_root = os.path.abspath(data_dir) if data_dir else DATA
    out = {}
    idx_path = os.path.join(data_root, 'schools_index.json')
    slugs = {}
    if os.path.exists(idx_path):
        meta = json.load(open(idx_path, encoding='utf-8')).get('meta', {})
        slugs = meta.get('areaSlug') or {}
    for _area, slug in slugs.items():
        p = os.path.join(data_root, 'schools', slug + '.json')
        if not os.path.exists(p):
            continue
        for s in json.load(open(p, encoding='utf-8')).get('schools', []):
            out[s['id']] = s
    return out


def base_schools(data_dir=None):
    p = os.path.join(BUILD, 'schools_base_v4.json')
    if os.path.exists(p) and not data_dir:
        return json.load(open(p, encoding='utf-8'))
    pub = published_data(data_dir=data_dir)
    return [
        {
            'shlIdfCd': s['id'],
            'name': s['name'],
            'area': s.get('area', ''),
            'district': s.get('district', ''),
            'kind': s.get('kind', ''),
        }
        for s in pub.values()
    ]


def _file_sha1(path):
    h = hashlib.sha1()
    with open(path, 'rb') as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def manifest_from_harvest(year, harvest_path=None, data_dir=None):
    """기존 수집 캐시(harvest_v4.json) 또는 배포 데이터(data/schools/*.json)로 기준 매니페스트를 만든다."""
    harvest_path = harvest_path or os.path.join(BUILD, 'harvest_v4.json')
    files = {}
    src_label = 'data/schools/*.json'
    if os.path.exists(harvest_path):
        src_label = 'build/harvest_v4.json'
        h = json.load(open(harvest_path, encoding='utf-8'))
        for k, rec in h.items():
            src = rec.get('files') or rec.get('downloaded') or []
            dl_map = {d.get('title'): d for d in (rec.get('downloaded') or []) if d.get('title')}
            entries = []
            for d in src:
                t = d.get('title')
                dl = dl_map.get(t) or {}
                f_local = os.path.join(BUILD, 'files_v4', dl.get('file', '')) if dl.get('file') else ''
                sha = d.get('sha1') or (dl.get('sha1')) or (_file_sha1(f_local) if f_local and os.path.exists(f_local) else None)
                entries.append({
                    'title': t,
                    'bytes': d.get('bytes') or dl.get('bytes'),
                    'ext': d.get('ext') or dl.get('ext'),
                    'sha1': sha,
                })
            files[k] = entries

    # harvest_v4.json 이 없거나 일부 학교가 빠진 경우 published data 에서 보충(UUID 보존)
    pub = published_data(data_dir=data_dir)
    for k, s in pub.items():
        if k in files and files[k]:
            continue
        titles = []
        if s.get('sourceFile'):
            titles.append(s['sourceFile'])
        # 이미 확인한 보조 첨부(공시에 추가된 편제·시간배당 보고서 등)는 변동으로 다시 잡지 않는다
        for alt in (s.get('sourceAlternatives') or []):
            t = alt.get('title') if isinstance(alt, dict) else alt
            if t and t not in titles:
                titles.append(t)
        for v in (s.get('versions') or {}).values():
            vf = v.get('f')
            if vf and vf not in titles:
                titles.append(vf)
        entries = []
        for t in titles:
            entries.append({
                'title': t,
                'bytes': None,
                'ext': os.path.splitext(t)[1].lower() or None,
                'sha1': None,
                'seedOnly': True,
            })
        files[k] = entries

    return {
        'version': str(year),
        'disclosureYear': str(year),
        'createdAt': datetime.date.today().isoformat(),
        'source': src_label,
        'schools': files,
    }


def changed_files(old, new):
    """첨부 목록 및 해시 비교 -> (신규 제목, 사라진 제목, 크기·해시 변경 제목)"""
    oldm = {(f.get('title') or ''): (f.get('bytes'), f.get('sha1')) for f in (old or []) if f.get('title')}
    newm = {(f.get('title') or ''): (f.get('bytes'), f.get('sha1')) for f in (new or []) if f.get('title')}
    added = [t for t in newm if t not in oldm]
    removed = [t for t in oldm if t not in newm]
    resized = []
    for t in newm:
        if t not in oldm:
            continue
        ob, osha = oldm[t]
        nb, nsha = newm[t]
        if (nb is not None and ob is not None and ob != nb) or (nsha and osha and osha != nsha):
            resized.append(t)
    return added, removed, resized


def detect_lifecycle_events(pub, neis_mapping_path=None):
    """기존 NEIS 매핑/공시 메타에서 폐교·통폐합·교명 변경 의심 학교를 식별한다(기존 데이터 무삭제 원칙)."""
    events = []
    mp_path = neis_mapping_path or os.path.join(BUILD, 'neis_cache', 'school_mapping.json')
    if os.path.exists(mp_path):
        try:
            mp = json.load(open(mp_path, encoding='utf-8'))
            for sid, rec in mp.items():
                fr = rec.get('failureReason') or ''
                st = rec.get('mappedStatus') or ''
                if fr in ('closed_school', 'merged_or_consolidated') or (st == 'unmapped' and fr):
                    sc = pub.get(sid) or {}
                    events.append({
                        'id': sid,
                        'name': sc.get('name') or rec.get('schoolName', ''),
                        'area': sc.get('area', ''),
                        'kind': fr,
                        'action': 'preserve_uuid_and_history',
                        'detail': f'NEIS 매핑 기준 {fr} — 영구 UUID·과거 편제 보존',
                    })
        except Exception:
            pass
    for sid, sc in pub.items():
        neis = sc.get('neis') or {}
        fr = neis.get('failureReason') or ''
        if fr in ('closed_school', 'merged_or_consolidated') and not any(e['id'] == sid for e in events):
            events.append({
                'id': sid,
                'name': sc.get('name', ''),
                'area': sc.get('area', ''),
                'kind': fr,
                'action': 'preserve_uuid_and_history',
                'detail': f'정적 NEIS 기준 {fr} — 영구 UUID·과거 편제 보존',
            })
    return events


def parse_actual_jg_year(html):
    m = re.search(r'name=["\']JG_YEAR["\'][^>]*value=["\'](\d{4})["\']', html or '', re.I)
    if not m:
        m = re.search(r'value=["\'](\d{4})["\'][^>]*name=["\']JG_YEAR["\']', html or '', re.I)
    return m.group(1) if m else None


def parse_school_name_from_html(html):
    m = re.search(r'<h2[^>]*class="[^"]*tit[^"]*"[^>]*>(.*?)</h2>', html or '', re.S)
    if not m:
        m = re.search(r'<span[^>]*id="[^"]*shlNm[^"]*"[^>]*>(.*?)</span>', html or '', re.S)
    if not m:
        return None
    txt = re.sub(r'<[^>]+>', '', m.group(1)).strip()
    return txt or None


def build_ordered_pool(schools, area=None, pub=None):
    """지역별로 고르게, 상태가 낮은 학교를 우선해 전체 풀 순서를 결정적으로 구성한다."""
    pool = [s for s in schools if not area or s['area'] == area]
    by_area = {}
    for s in pool:
        by_area.setdefault(s['area'], []).append(s)
    rank = {'needs_manual': 0, 'partial': 1, 'verified': 2}
    pub = pub or {}
    for a in by_area:
        by_area[a].sort(key=lambda s: (rank.get((pub.get(s['shlIdfCd']) or {}).get('dataStatus'), 3), s['name'], s['shlIdfCd']))
    areas = [a for a in AREA_ORDER if a in by_area] + sorted(a for a in by_area if a not in AREA_ORDER)
    out, i = [], 0
    while areas:
        for a in list(areas):
            lst = by_area[a]
            if i < len(lst):
                out.append(lst[i])
            else:
                areas.remove(a)
        i += 1
    return out


def pick_sample(schools, limit, area=None, pub=None):
    """지역별로 고르게, 상태가 낮은 학교를 우선해 표본을 만든다(결정적)."""
    ordered = build_ordered_pool(schools, area=area, pub=pub)
    if not limit or limit <= 0 or limit >= len(ordered):
        return ordered
    return ordered[:limit]


def load_checkpoint(path, year, total_schools):
    if path and os.path.exists(path):
        try:
            ck = json.load(open(path, encoding='utf-8'))
            if int(ck.get('year') or 0) == int(year) and int(ck.get('totalSchools') or 0) == int(total_schools):
                return ck
        except Exception:
            pass
    return {
        'year': int(year),
        'totalSchools': int(total_schools),
        'cursor': 0,
        'inspectedIds': [],
        'cycleCount': 0,
        'coveragePct': 0.0,
        'lastRunAt': None,
    }


def save_checkpoint(path, ck):
    if not path:
        return
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(ck, f, ensure_ascii=False, indent=2)


def select_targets(pool, limit, rotate=False, rotate_weekly=False, rotation_slot=None,
                   checkpoint_path=None, year=None):
    """전체/순환(체크포인트)/주간슬롯(CI)/고정표본 대상 학교를 선정하고 진행 정보를 반환한다."""
    total = len(pool)
    if total == 0:
        return [], {'mode': 'empty', 'totalSchools': 0, 'windowStart': 0, 'windowEnd': 0,
                    'slot': 0, 'totalSlots': 0, 'checkedInCycle': 0, 'coveragePct': 0.0, 'cycleCount': 0}, None

    if not limit or limit <= 0 or limit >= total:
        return pool, {
            'mode': 'full', 'totalSchools': total, 'windowStart': 0, 'windowEnd': total,
            'slot': 0, 'totalSlots': 1, 'checkedInCycle': total, 'coveragePct': 100.0, 'cycleCount': 1,
        }, None

    if rotate_weekly:
        total_slots = max(1, (total + limit - 1) // limit)
        if rotation_slot is None:
            iso_y, iso_w, _ = datetime.date.today().isocalendar()
            slot = ((iso_y * 53 + iso_w) - 1) % total_slots
        else:
            slot = int(rotation_slot) % total_slots
        start = slot * limit
        end = min(total, start + limit)
        targets = pool[start:end]
        return targets, {
            'mode': 'weekly_slot',
            'slot': slot,
            'totalSlots': total_slots,
            'totalSchools': total,
            'windowStart': start,
            'windowEnd': end,
            'checkedInCycle': end,
            'coveragePct': round(end * 100.0 / total, 1),
            'cycleCount': None,
        }, None

    if rotate:
        ck = load_checkpoint(checkpoint_path, year or datetime.date.today().year, total)
        cursor = int(ck.get('cursor') or 0) % total
        end = min(total, cursor + limit)
        targets = pool[cursor:end]
        inspected = list(dict.fromkeys((ck.get('inspectedIds') or []) + [s['shlIdfCd'] for s in targets]))
        completed_cycle = end >= total or len(inspected) >= total
        cycle_count = int(ck.get('cycleCount') or 0) + (1 if completed_cycle else 0)
        cov_pct = round(min(total, len(inspected)) * 100.0 / total, 1)
        next_ck = {
            'year': int(year or datetime.date.today().year),
            'totalSchools': total,
            'cursor': 0 if completed_cycle else end,
            'inspectedIds': [] if completed_cycle else inspected,
            'cycleCount': cycle_count,
            'lastCycleCoveragePct': cov_pct,
            'coveragePct': 0.0 if completed_cycle else cov_pct,
            'lastRunAt': datetime.datetime.now().isoformat(timespec='seconds'),
        }
        info = {
            'mode': 'checkpoint',
            'slot': cursor // limit,
            'totalSlots': max(1, (total + limit - 1) // limit),
            'totalSchools': total,
            'windowStart': cursor,
            'windowEnd': end,
            'checkedInCycle': len(inspected),
            'coveragePct': cov_pct,
            'cycleCount': cycle_count,
            'checkpointCompletedCycle': completed_cycle,
        }
        return targets, info, next_ck

    targets = pool[:limit]
    return targets, {
        'mode': 'sample',
        'slot': 0,
        'totalSlots': max(1, (total + limit - 1) // limit),
        'totalSchools': total,
        'windowStart': 0,
        'windowEnd': len(targets),
        'checkedInCycle': len(targets),
        'coveragePct': round(len(targets) * 100.0 / total, 1),
        'cycleCount': 0,
    }, None


def probe_next_year_disclosure(harvest, next_year, pool, offline=False):
    """차년도(year+1) 공시 발표 여부를 대표 2개교 조회로 점검한다(미발표 시 임의 생성 금지)."""
    probe_targets = []
    seen_areas = set()
    for s in pool:
        if s['area'] not in seen_areas:
            probe_targets.append(s)
            seen_areas.add(s['area'])
        if len(probe_targets) >= 2:
            break
    if offline:
        p = build_curr_params(next_year)
        assert p['JG_YEAR'] == str(next_year)
        return {
            'year': next_year,
            'disclosureStatus': 'offline_skipped',
            'checked': 0,
            'attachmentsSeen': 0,
            'targets': [s['shlIdfCd'] for s in probe_targets],
        }
    curr_p = build_curr_params(next_year)
    checked, att_total, errs = 0, 0, 0
    for s in probe_targets:
        try:
            html = harvest.post_html('https://www.schoolinfo.go.kr/ei/pp/Pneipp_b14_s0p.do',
                                     dict(curr_p, SHL_IDF_CD=s['shlIdfCd']))
            actual_y = parse_actual_jg_year(html)
            raw_files = harvest.parse_attachments(html)
            files = [] if (actual_y and actual_y != str(next_year)) else raw_files
            checked += 1
            att_total += len(files)
        except Exception:
            errs += 1
    if checked == 0 and errs > 0:
        status = 'error'
    elif att_total > 0:
        status = 'published'
    else:
        status = 'unpublished'
    return {
        'year': next_year,
        'disclosureStatus': status,
        'checked': checked,
        'attachmentsSeen': att_total,
        'targets': [s['shlIdfCd'] for s in probe_targets],
    }


def _as_list(v):
    if isinstance(v, dict):
        return list(v.values())
    return v or []


def subjects_diff(old, new):
    """과목 목록 비교 — 이름 기준"""
    o = {x['name']: x for x in _as_list(old)}
    n = {x['name']: x for x in _as_list(new)}
    added = sorted(set(n) - set(o))
    removed = sorted(set(o) - set(n))
    changed = []
    for k in sorted(set(o) & set(n)):
        a, b = o[k], n[k]
        fields = []
        if sorted(a.get('grades') or []) != sorted(b.get('grades') or []):
            fields.append('학년 ' + ','.join(map(str, a.get('grades') or [])) + '→' + ','.join(map(str, b.get('grades') or [])))
        if sorted(a.get('terms') or []) != sorted(b.get('terms') or []):
            fields.append('학기 ' + ','.join(map(str, a.get('terms') or [])) + '→' + ','.join(map(str, b.get('terms') or [])))
        if a.get('credit') != b.get('credit'):
            fields.append('학점 ' + str(a.get('credit')) + '→' + str(b.get('credit')))
        if bool(a.get('conditional')) != bool(b.get('conditional')):
            fields.append('택1 ' + str(bool(a.get('conditional'))) + '→' + str(bool(b.get('conditional'))))
        if fields:
            changed.append({'name': k, 'fields': fields})
    return added, removed, changed


def write_github_outputs(report):
    gh_out = os.environ.get('GITHUB_OUTPUT')
    if not gh_out:
        return
    next_probe = report.get('nextYearProbe') or {}
    rot = report.get('rotationProgress') or {}
    next_published = next_probe.get('disclosureStatus') == 'published'
    changes_detected = (
        int(report.get('changedSchools') or 0) > 0
        or len(report.get('failures') or []) > 0
        or next_published
    )
    window_str = f"{rot.get('windowStart', 0)}..{rot.get('windowEnd', 0)}/{rot.get('totalSchools', 0)}"
    with open(gh_out, 'a', encoding='utf-8') as f:
        f.write(f"changes_detected={'true' if changes_detected else 'false'}\n")
        f.write(f"changed_schools={int(report.get('changedSchools') or 0)}\n")
        f.write(f"failures={len(report.get('failures') or [])}\n")
        f.write(f"disclosure_status={report.get('disclosureStatus', 'unknown')}\n")
        f.write(f"target_year={report.get('year', '')}\n")
        f.write(f"next_year={next_probe.get('year', '')}\n")
        f.write(f"next_year_status={next_probe.get('disclosureStatus', 'skipped')}\n")
        f.write(f"rotation_mode={rot.get('mode', 'sample')}\n")
        f.write(f"rotation_window={window_str}\n")
        f.write(f"coverage_pct={rot.get('coveragePct', 0.0)}\n")


def main():
    ap = argparse.ArgumentParser()
    env_year = os.environ.get('SC_DISCLOSURE_YEAR', '').strip()
    default_year = int(env_year) if env_year.isdigit() else datetime.date.today().year
    ap.add_argument('--year', type=int, default=default_year,
                    help='조회할 학교알리미 공시 연도(기본: 당해 연도 자동 인식, 예: 2026 / 2027)')
    ap.add_argument('--dry-run', action='store_true', default=True)
    ap.add_argument('--apply', dest='dry_run', action='store_false')
    ap.add_argument('--limit', type=int, default=24, help='표본 학교 수(0=전체)')
    ap.add_argument('--area', default=None, help='시·도 하나만')
    ap.add_argument('--budget', type=float, default=240.0, help='네트워크 작업 시간 상한(초)')
    ap.add_argument('--rotate', action='store_true',
                    help='체크포인트(build/yearly/<연도>/checkpoint.json) 기반 전국 순환 점검')
    ap.add_argument('--rotate-weekly', action='store_true',
                    help='ISO 주차 기반 무상태 전국 순환 점검(CI 주간 배치용)')
    ap.add_argument('--rotation-slot', type=int, default=None,
                    help='--rotate-weekly 슬롯 강제 지정(테스트용)')
    ap.add_argument('--checkpoint-file', default=None,
                    help='--rotate 체크포인트 JSON 경로 오버라이드')
    ap.add_argument('--probe-next-year', action='store_true',
                    help='대상 연도의 차년도(year+1) 공시 발표 여부 추가 점검')
    ap.add_argument('--bootstrap', action='store_true', help='현재 수집/배포 데이터로 기준 매니페스트 생성 후 종료')
    ap.add_argument('--report-only', action='store_true', help='저장된 diff.json 으로 리포트만 다시 쓴다')
    ap.add_argument('--reparse', action='store_true',
                    help='첨부가 그대로여도 현재 공시 파일을 다시 파싱해 배포 데이터와 대조한다(파서 개선 점검)')
    ap.add_argument('--verify-hashes', action='store_true',
                    help='첨부 제목이 같아도 실제 파일을 내려받아 SHA-1 해시 변화를 검증한다')
    ap.add_argument('--data-dir', default=None,
                    help='사본 검증/적용 대상 data 디렉토리(기본: data/)')
    ap.add_argument('--offline-preflight', action='store_true',
                    help='외부 네트워크 호출 없이 모듈 로드·1,811교 색인·순환·diff 로직만 오프라인 점검')
    a = ap.parse_args()

    year = a.year
    d = paths_for(year)
    man_path = os.path.join(d, 'manifest.json')
    diff_path = os.path.join(d, 'diff.json')
    ckpt_path = a.checkpoint_file or os.path.join(d, 'checkpoint.json')
    data_root = os.path.abspath(a.data_dir) if a.data_dir else DATA

    if a.bootstrap:
        man = manifest_from_harvest(year, data_dir=data_root)
        with open(man_path, 'w', encoding='utf-8') as f:
            json.dump(man, f, ensure_ascii=False, indent=1)
        print(f'매니페스트 생성 {man_path} — {len(man["schools"])}교 (공시년도 {year})')
        return

    if a.report_only:
        if not os.path.exists(diff_path):
            print('diff.json 이 없습니다 — 먼저 --dry-run 으로 한 번 돌리세요')
            return
        report = json.load(open(diff_path, encoding='utf-8'))
        write_report(d, report, year)
        print('리포트 재작성', os.path.join(d, 'diff_report.md'))
        return

    harvest = load_module('hv4', os.path.join(BASE, 'scripts', '25_harvest_v4.py'))
    parse = load_module('pv2', os.path.join(BASE, 'scripts', '15_parse_v2.py'))

    schools = base_schools(data_dir=data_root)
    pub = published_data(data_dir=data_root)
    ordered_pool = build_ordered_pool(schools, a.area, pub)
    sample, rotation_info, next_checkpoint = select_targets(
        ordered_pool, a.limit,
        rotate=a.rotate, rotate_weekly=a.rotate_weekly,
        rotation_slot=a.rotation_slot, checkpoint_path=ckpt_path, year=year,
    )

    if a.offline_preflight:
        assert len(pub) == 1811 and len(schools) == 1811, f'unexpected schools count: pub={len(pub)}, base={len(schools)}'
        assert hasattr(harvest, 'parse_attachments') and hasattr(parse, 'parse_file')
        curr_p = build_curr_params(year)
        dl_p = build_download_params('TEST_ID', '1', year)
        assert curr_p['JG_YEAR'] == str(year) and dl_p['JG_YEAR'] == str(year)
        next_probe = probe_next_year_disclosure(harvest, year + 1, ordered_pool, offline=True) if a.probe_next_year else None
        print(
            f'OFFLINE_PREFLIGHT_OK: year={year}, schools={len(pub)}, sample={len(sample)}, '
            f'rot={rotation_info.get("mode")}({rotation_info.get("windowStart")}..{rotation_info.get("windowEnd")}), '
            f'nextProbe={next_probe.get("disclosureStatus") if next_probe else "off"}, mode={"dry-run" if a.dry_run else "apply"}'
        )
        return

    man = json.load(open(man_path, encoding='utf-8')) if os.path.exists(man_path) else manifest_from_harvest(year, data_dir=data_root)
    man_schools = man.setdefault('schools', {})
    harvested = json.load(open(os.path.join(BUILD, 'harvest_v4.json'), encoding='utf-8')) if (a.reparse and os.path.exists(os.path.join(BUILD, 'harvest_v4.json'))) else {}

    curr_params = build_curr_params(year)
    stud_params = build_student_params(year)
    lifecycle_events = detect_lifecycle_events(pub)

    print(
        f'공시년도 {year} · 대상 {len(sample)}교(모드={rotation_info.get("mode")} '
        f'{rotation_info.get("windowStart")}..{rotation_info.get("windowEnd")}/{rotation_info.get("totalSchools")}, '
        f'진행률 {rotation_info.get("coveragePct")}%) · '
        f'{"모의(dry-run)" if a.dry_run else f"적용(apply:{os.path.relpath(data_root, BASE)})"} · 기준 매니페스트 {len(man_schools)}교'
    )

    t0 = time.time()
    changes, failures, skipped, checked, unchanged = [], [], [], 0, 0
    total_attachments_seen = 0

    for s in sample:
        if time.time() - t0 > a.budget:
            print('  …예산 소진, 다음 회차로 넘깁니다')
            skipped.append({'id': s['shlIdfCd'], 'name': s['name'], 'reason': '시간 예산 초과로 미확인'})
            continue
        key = s['shlIdfCd']
        rec = {
            'id': key, 'name': s['name'], 'area': s['area'], 'district': s['district'],
            'yearAxes': build_year_axes(year, (pub.get(key) or {}).get('cohortYear')),
        }
        try:
            html = harvest.post_html('https://www.schoolinfo.go.kr/ei/pp/Pneipp_b14_s0p.do',
                                     dict(curr_params, SHL_IDF_CD=key))
            actual_jg_year = parse_actual_jg_year(html)
            raw_files = harvest.parse_attachments(html)
            if actual_jg_year and actual_jg_year != str(year):
                # 요청한 공시연도(예: 2027)가 아직 미발표되어 서버가 이전 연도(예: 2026)로 폴백한 경우
                files = []
                rec['serverFallbackYear'] = actual_jg_year
            else:
                files = raw_files
            total_attachments_seen += len(files)

            # 교명 변경 또는 공시 부재(폐교 등) 참고 확인 — 기존 데이터 삭제 금지
            if not files:
                try:
                    info_html = harvest.post_html('https://www.schoolinfo.go.kr/ei/pp/Pneipp_b01_s0p.do',
                                                  dict(stud_params, SHL_IDF_CD=key))
                    live_nm = parse_school_name_from_html(info_html)
                    if live_nm and live_nm != s['name']:
                        lifecycle_events.append({
                            'id': key, 'name': s['name'], 'area': s['area'],
                            'kind': 'name_changed', 'liveName': live_nm,
                            'action': 'preserve_uuid_and_history',
                            'detail': f'공시 교명 변동 감지({s["name"]} -> {live_nm}), 영구 UUID 유지',
                        })
                except Exception:
                    pass

            rec['filesNow'] = files
            old = man_schools.get(key, [])
            is_seed_only = bool(old) and all(o.get('seedOnly') for o in old)
            curr_files = [f for f in files if harvest.score(f['title']) >= 0] or (
                [max(files, key=lambda f: harvest.score(f['title']))] if files and any(harvest.score(f['title']) >= -2 for f in files) else []
            )
            if is_seed_only:
                # sourceFile 기반 부트스트랩: 학사일정 등 부수 첨부는 무시하고 편제 핵심 첨부의 교체·신규만 판정
                old_titles = {o.get('title') for o in old if o.get('title')}
                top_live = max(curr_files, key=lambda f: harvest.score(f['title'])) if curr_files else None
                added, removed, resized = [], [], []
                if top_live and top_live['title'] not in old_titles:
                    added = [top_live['title']]
                elif not curr_files and old_titles:
                    removed = sorted(old_titles)
            else:
                added, removed, resized = changed_files(old, curr_files if curr_files else files)

            # 첨부 제목은 같더라도 --verify-hashes 시 최고 점수 편제 첨부의 SHA-1 을 직접 대조한다
            if a.verify_hashes and curr_files and not (added or removed or resized):
                top_f = max(curr_files, key=lambda f: harvest.score(f['title']))
                dl_q = harvest.urllib.parse.urlencode(build_download_params(key, top_f['seq'], year))
                raw_chk = harvest.op().open('https://www.schoolinfo.go.kr/servlets/EiFileDownLoad.do?' + dl_q, timeout=180).read()
                new_sha = hashlib.sha1(raw_chk).hexdigest()
                old_entry = next((o for o in old if o.get('title') == top_f['title']), None)
                if old_entry and old_entry.get('sha1') and old_entry['sha1'] != new_sha:
                    resized = [top_f['title']]
                elif old_entry and not old_entry.get('sha1'):
                    old_entry['sha1'] = new_sha
                    old_entry['bytes'] = len(raw_chk)
                top_f['sha1'] = new_sha
                top_f['bytes'] = len(raw_chk)

            rec['added'], rec['removed'], rec['resized'] = added, removed, resized
            checked += 1
            if not (added or removed or resized):
                unchanged += 1
                if not a.reparse:
                    continue
                pub_school = pub.get(key) or {}
                src = None
                for f in harvested.get(key, {}).get('downloaded', []):
                    if f.get('title') == pub_school.get('sourceFile'):
                        src = f
                        break
                if not src:
                    continue
                path = os.path.join(BUILD, 'files_v4', src['file'])
                if not os.path.exists(path):
                    continue
                r = parse.parse_file(path, src['ext'])
                rec['reparsed'] = [{'file': src['title'], 'status': r['status'],
                                    'subjects': len(r.get('subjects') or {}), 'cohortYear': r.get('cohortYear'),
                                    'note': '첨부 동일 · 재파싱'}]
                add, rem, chg = subjects_diff(pub_school.get('subjects'), r.get('subjects') or {})
                if not (add or rem or chg) and r['status'] == pub_school.get('dataStatus'):
                    continue
                rec['diff'] = {'oldStatus': pub_school.get('dataStatus'), 'newStatus': r['status'],
                               'oldCohort': pub_school.get('cohortYear'), 'newCohort': r.get('cohortYear'),
                               'subjectsAdded': add[:40], 'subjectsRemoved': rem[:40], 'subjectsChanged': chg[:40],
                               'countAdded': len(add), 'countRemoved': len(rem), 'countChanged': len(chg),
                               'kind': 'reparse'}
                rec['kind'] = 'reparse'
                changes.append(rec)
                continue

            # 신규·수정 편제 첨부(score >= 0 우선)만 내려받아 파싱
            pool_cands = [f for f in files if f['title'] in set(added) | set(resized) and harvest.score(f['title']) >= 0]
            cands = sorted(pool_cands, key=lambda f: harvest.score(f['title']), reverse=True)[:2]
            rec['reparsed'] = []
            for c in cands:
                q = harvest.urllib.parse.urlencode(build_download_params(key, c['seq'], year))
                raw = harvest.op().open('https://www.schoolinfo.go.kr/servlets/EiFileDownLoad.do?' + q, timeout=180).read()
                ext = harvest.ext_of(raw, c['title'])
                fn = re.sub(r'[^\w가-힣.\-]+', '_', f"{s['name']}__{c['title']}")[-120:]
                fn = fn if os.path.splitext(fn)[1].lower() == ext else fn + ext
                path = os.path.join(d, 'files', fn)
                with open(path, 'wb') as wf:
                    wf.write(raw)
                sha_full = hashlib.sha1(raw).hexdigest()
                c['sha1'] = sha_full
                c['bytes'] = len(raw)
                r = parse.parse_file(path, ext)
                r['file'] = c['title']
                rec['yearAxes'] = build_year_axes(year, r.get('cohortYear') or (pub.get(key) or {}).get('cohortYear'))
                rec['reparsed'].append({'file': c['title'], 'bytes': len(raw), 'sha1': sha_full[:12],
                                        'sha1Full': sha_full, 'status': r['status'],
                                        'subjects': len(r.get('subjects') or {}),
                                        'cohortYear': r.get('cohortYear'), 'path': path})
                old_pub = pub.get(key)
                if old_pub and r.get('subjects'):
                    add, rem, chg = subjects_diff(old_pub.get('subjects'), r['subjects'])
                    rec['diff'] = {'oldStatus': old_pub.get('dataStatus'), 'newStatus': r['status'],
                                   'oldCohort': old_pub.get('cohortYear'), 'newCohort': r.get('cohortYear'),
                                   'subjectsAdded': add[:40], 'subjectsRemoved': rem[:40], 'subjectsChanged': chg[:40],
                                   'countAdded': len(add), 'countRemoved': len(rem), 'countChanged': len(chg)}
            changes.append(rec)
        except Exception as e:
            failures.append({'id': key, 'name': s['name'], 'reason': f'{type(e).__name__}: {str(e)[:160]}'})
            harvest._local.op = None

    # 모든 조회교에서 첨부 0건이면 해당 공시 연도 미발표로 판정하고 기존 데이터 절대 유지
    if checked > 0 and total_attachments_seen == 0:
        disclosure_status = 'unpublished'
        changes = []
        unchanged = checked
    elif checked > 0:
        disclosure_status = 'published'
    else:
        disclosure_status = 'unknown'

    next_probe = probe_next_year_disclosure(harvest, year + 1, ordered_pool, offline=False) if a.probe_next_year else None
    if next_checkpoint is not None:
        save_checkpoint(ckpt_path, next_checkpoint)

    report = {
        'generatedAt': datetime.datetime.now().isoformat(timespec='seconds'),
        'year': year,
        'disclosureYear': str(year),
        'disclosureStatus': disclosure_status,
        'totalAttachmentsSeen': total_attachments_seen,
        'mode': 'dry-run' if a.dry_run else 'apply',
        'dataDir': os.path.relpath(data_root, BASE).replace('\\', '/'),
        'rotationProgress': rotation_info,
        'nextYearProbe': next_probe,
        'targets': len(sample),
        'checked': checked,
        'unchanged': unchanged,
        'changedSchools': len(changes),
        'failures': failures,
        'skipped': skipped,
        'lifecycleEvents': lifecycle_events,
        'changes': changes,
        'note': (f'{year}학년도 공시 미발표 상태(첨부 0건) — 기존 데이터 전수 유지'
                 if disclosure_status == 'unpublished'
                 else ('dry-run 은 사이트 데이터를 바꾸지 않는다. 매니페스트도 갱신하지 않는다.' if a.dry_run else '사본/운영 데이터 적용 완료')),
    }
    with open(diff_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    write_report(d, report, year)
    write_github_outputs(report)

    if not a.dry_run and disclosure_status != 'unpublished':
        for c in changes:
            man_schools[c['id']] = [
                {'title': f['title'], 'bytes': f.get('bytes'), 'sha1': f.get('sha1')}
                for f in c.get('filesNow', [])
            ]
        man['updatedAt'] = report['generatedAt']
        with open(man_path, 'w', encoding='utf-8') as f:
            json.dump(man, f, ensure_ascii=False, indent=1)
        n = archive_years(changes, disclosure_year=year, data_dir=data_root)
        rebuilder = load_module('ridx', os.path.join(BASE, 'scripts', 'rebuild_indexes_v2.py'))
        rebuilder.run(verify_only=False, data_dir=data_root)
        print(f'연도별 버전 아카이브 — {n}교 반영 + 색인/통계 재구축 완료 ({os.path.relpath(data_root, BASE)})')
    elif not a.dry_run and disclosure_status == 'unpublished':
        print(f'[INFO] {year}학년도 공시 미발표(첨부 0건) — 데이터 변경 없이 종료합니다.')

    next_msg = (f" | 차년도({next_probe['year']})={next_probe['disclosureStatus']}" if next_probe else '')
    print(f'공시상태={disclosure_status}{next_msg} | 확인 {checked}교 · 변경 없음 {unchanged}교 · 변경 {len(changes)}교 · 실패 {len(failures)}교 · 예산 미확인 {len(skipped)}교 · 생애주기 {len(lifecycle_events)}건')
    print('리포트', os.path.join(d, 'diff_report.md'))


def archive_years(changes, disclosure_year=2026, data_dir=None):
    """새로 받은 공시 파일에서 읽은 입학년도별 편제를 대상 데이터의 `versions` 에 누적한다(기존 연도·NEIS 정보 보존)."""
    import cohortdocs
    import cohort_store
    data_root = os.path.abspath(data_dir) if data_dir else DATA
    v30 = load_module('v30r', os.path.join(BASE, 'scripts', '30_build_versions.py'))
    subj = json.load(open(os.path.join(data_root, 'subjects.json'), encoding='utf-8'))
    dict_keys = {v30.key_of(x['name']) for x in subj['subjects']}
    v30._init(dict_keys)
    allowed_years = {str(y) for y in range(2024, max(2028, int(disclosure_year) + 2))}

    by_area = {}
    for c in changes:
        paths = [r.get('path') for r in (c.get('reparsed') or [])
                 if r.get('path') and os.path.exists(r['path'])]
        if paths:
            by_area.setdefault(c['area'], []).append((c, paths))

    written = 0
    for area, items in by_area.items():
        doc = cohort_store.load_area(area, data_dir=data_root)
        smap = {s['id']: s for s in doc['schools']}
        for c, paths in items:
            s = smap.get(c['id'])
            if not s:
                continue
            got, seen = {}, set()
            for p in paths:
                try:
                    vs = cohortdocs.doc_versions(p, os.path.splitext(p)[1])
                except Exception:
                    continue
                for y, d in vs.items():
                    if y not in allowed_years:
                        continue
                    seen.add(y)
                    subs = v30.clean(d.get('subjects'), v30.DICT_KEYS)
                    if len(subs) < v30.MIN_SUBJECTS:
                        continue
                    with_terms = sum(1 for x in subs if x['terms'])
                    known = sum(1 for x in subs if v30.subjectdict.is_known(x['name']))
                    old = got.get(y)
                    if old and (old['with_terms'], old['known'], len(old['subjects'])) >= (with_terms, known, len(subs)):
                        continue
                    st = 'verified' if known >= v30.VERIFIED_SUBJECTS and with_terms >= 5 else 'partial'
                    reason = '' if st == 'verified' else '%s학년도 입학생 편제표 일부만 인식(과목 %d개)' % (y, len(subs))
                    got[y] = {'st': st, 'r': reason, 'f': os.path.basename(p), 'subjects': subs,
                              'with_terms': with_terms, 'known': known}
            if not got:
                continue
            base_year = s.get('cohortYear')
            cur = cohort_store.decode_versions(doc, s)
            keep = {}
            for y, v in got.items():
                if base_year and str(base_year) == y:
                    continue
                if y in cur and cur[y].get('st') == 'verified':
                    continue
                if y in cur and cur[y].get('neis'):
                    v['neis'] = cur[y]['neis']
                keep[y] = v
            if not keep:
                continue
            cohort_store.set_versions(doc, s, keep, seen=seen, base_year=base_year)
            written += 1
        cohort_store.save_area(area, doc, data_dir=data_root)
    if written:
        cnt = cohort_store.refresh_index(data_dir=data_root)
        print('연도별 학교 수:', cnt)
    return written


def write_report(d, report, year):
    rot = report.get('rotationProgress') or {}
    np = report.get('nextYearProbe') or {}
    lines = [
        f'# 연간 갱신 diff 리포트 — {year}학년도 공시 기준',
        '',
        f"- 실행: {report['generatedAt']} ({report['mode']}) · 공시 상태: **{report.get('disclosureStatus', 'unknown')}**",
        f"- 차년도({np.get('year', year + 1)}) 공시 확인: **{np.get('disclosureStatus', 'not_probed')}** (확인 {np.get('checked', 0)}교 · 첨부 {np.get('attachmentsSeen', 0)}건)",
        f"- 순환 점검: `{rot.get('mode', 'sample')}` · 구간 `{rot.get('windowStart', 0)}..{rot.get('windowEnd', 0)}/{rot.get('totalSchools', 0)}` · 주기 진행률 **{rot.get('coveragePct', 0.0)}%**",
        f"- 연도 축: 공시년도 `{year}` · 입학년도(파싱별) · 수강 학년도(NEIS/수업) · 대입학년도(`cohortYear+3`)",
        f"- 대상 {report['targets']}교 · 확인 {report['checked']}교 · 변경 없음 {report['unchanged']}교 · "
        f"변경 {report['changedSchools']}교 · 실패 {len(report['failures'])}교 · 예산 미확인 {len(report.get('skipped') or [])}교 · 생애주기 이벤트 {len(report.get('lifecycleEvents') or [])}건",
        '- 단계: 2-가 첨부 목록 재조회 → 신규/교체/해시 비교 → 해당 학교만 내려받아 재파싱 → 배포 데이터와 diff (미확인·실패 시 기존 자료 무삭제)',
        '',
        '## 1. 신규·교체 공시 감지',
        '',
    ]
    attach = [c for c in report['changes'] if c.get('kind') != 'reparse']
    reparsed = [c for c in report['changes'] if c.get('kind') == 'reparse']
    if report.get('disclosureStatus') == 'unpublished':
        lines.append(f'{year}학년도 공시자료가 아직 발표되지 않았습니다(조회교 첨부 0건). 임의 데이터를 생성하지 않고 기존 데이터를 그대로 유지합니다.')
    elif not attach:
        lines.append('이번 회차에는 신규·교체 첨부가 없었습니다. (같은 공시를 다시 확인한 결과입니다.)')
    else:
        lines += ['| 학교 | 지역 | 신규 첨부 | 교체 | 새 상태 | 과목 증감 |', '|---|---|---|---|---|---|']
        for c in attach:
            df = c.get('diff') or {}
            lines.append('| {name} | {area} {district} | {add} | {res} | {old}→{new} | +{ca} / -{cr} |'.format(
                name=c['name'], area=c['area'], district=c['district'],
                add=', '.join(c.get('added') or []) or '–', res=', '.join(c.get('resized') or []) or '–',
                old=df.get('oldStatus', '–'), new=df.get('newStatus', '–'),
                ca=df.get('countAdded', 0), cr=df.get('countRemoved', 0)))
    lines += [
        '',
        '## 1-B. 재파싱 대조(첨부 동일 · 파서 개선 점검)',
        '',
        '> 재파싱 값은 파서가 뽑은 원출력이다. 배포 데이터는 과목명 검증(표준 과목명·빈도)을 한 번 더 거치므로,',
        '> 여기서 과목이 늘어난 학교가 곧바로 사이트 과목이 늘어난다는 뜻은 아니다. 검토 후 반영 여부를 정한다.',
        '',
    ]
    if not reparsed:
        lines.append('재파싱으로 달라진 학교가 없습니다.')
    else:
        lines += ['| 학교 | 지역 | 이전 상태 | 재파싱 상태 | 과목 + | 과목 − | 항목 변경 |', '|---|---|---|---|---|---|---|']
        for c in reparsed:
            df = c.get('diff') or {}
            lines.append('| {name} | {area} {district} | {old} | {new} | +{ca} | -{cr} | {cc} |'.format(
                name=c['name'], area=c['area'], district=c['district'], old=df.get('oldStatus'), new=df.get('newStatus'),
                ca=df.get('countAdded', 0), cr=df.get('countRemoved', 0), cc=df.get('countChanged', 0)))

    l_events = report.get('lifecycleEvents') or []
    lines += ['', '## 2. 학교 생애주기(신설·폐교·통폐합·교명 변경) 감지 — 기존 UUID·과거 자료 보존', '']
    if not l_events:
        lines.append('신규 생애주기 변동 없음.')
    else:
        for ev in l_events[:50]:
            lines.append(f"- **{ev.get('name')}** (`{ev.get('id')}`, {ev.get('area', '')}): `{ev.get('kind')}` — {ev.get('detail')}")

    lines += ['', '## 3. 학교별 상세', '']
    for c in report['changes']:
        df = c.get('diff')
        axes = c.get('yearAxes') or {}
        lines.append(f"### {c['name']} ({c['area']} {c['district']})")
        lines.append(f"- 연도 축: 공시 `{axes.get('disclosureYear')}` / 입학 `{axes.get('cohortYear')}` / 대입 `{axes.get('admissionYear')}`")
        lines.append(f"- 첨부: 신규 {c.get('added') or '없음'} · 교체 {c.get('resized') or '없음'} · 사라짐 {c.get('removed') or '없음'}")
        for r in c.get('reparsed', []):
            lines.append(f"- 재파싱: 「{r['file']}」 {r['status']} · 과목 {r['subjects']} · 입학년도 {r.get('cohortYear')}"
                         + (f" (sha1 {r['sha1']})" if r.get('sha1') else '')
                         + (f" — {r['note']}" if r.get('note') else ''))
        if df:
            lines.append(f"- 상태: {df.get('oldStatus')} → {df.get('newStatus')} · 기준 학년도 {df.get('oldCohort')} → {df.get('newCohort')}")
            lines.append(f"- 과목: +{df.get('countAdded')} / -{df.get('countRemoved')} / 변경 {df.get('countChanged')}")
            if df.get('subjectsAdded'):
                lines.append('  - 추가: ' + ', '.join(df['subjectsAdded']))
            if df.get('subjectsRemoved'):
                lines.append('  - 삭제: ' + ', '.join(df['subjectsRemoved']))
            for ch in (df.get('subjectsChanged') or [])[:10]:
                lines.append(f"  - 변경: {ch['name']} ({'; '.join(ch['fields'])})")
        lines.append('')
    if report.get('skipped'):
        lines += ['### 예산으로 확인하지 못한 학교(다음 회차 자동 재확인)', '']
        for f in report['skipped']:
            lines.append(f"- {f['name']} ({f['id']})")
        lines.append('')
    lines += ['## 4. 미갱신·실패 목록(기존 데이터 유지)', '']
    if report['failures']:
        for f in report['failures']:
            lines.append(f"- {f['name']} ({f['id']}): {f['reason']}")
    else:
        lines.append('없음')
    lines += [
        '',
        '## 5. 다음 회차',
        '',
        '- 신규 공시는 보통 3월 말~5월 초에 2-가가 갱신됩니다.',
        '- `--dry-run --year <연도>`로 먼저 확인하고, diff를 검토한 뒤 관리자 승인(`publish_data.bat` / `--apply`)으로 반영하세요.',
        '- 실패 학교는 기존 데이터를 삭제하지 않고 다음 회차에 자동으로 다시 확인됩니다.',
        '',
    ]
    with open(os.path.join(d, 'diff_report.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    if report['failures']:
        with open(os.path.join(d, 'failures.txt'), 'w', encoding='utf-8') as f:
            f.write('\n'.join(f"{f['name']}\t{f['id']}\t{f['reason']}" for f in report['failures']))


if __name__ == '__main__':
    main()
