#!/usr/bin/env python3
"""W2-06: NEIS OpenAPI 시간표(hisTimetable) 기반 실개설 보조 검증 모듈.

원칙 (AGENTS.md §4):
  - 인증키는 환경변수 NEIS_API_KEY 또는 프로젝트 루트 `.env`에서 읽는다. 소스코드/로그/저장소에 기록 금지.
  - NEIS_API_KEY 미제공(또는 --no-dotenv) 시 실수집은 BLOCKED 상태로 명시 종료(오류 코드 2 반환).
  - --fixture 모드에서는 로컬 JSON 픽스처로 실개설 병합(actualClassStatus)을 결정적으로 검증한다.
  - 과목명 또는 공식 과목 ID와 입학년도·학기가 일치하는 관측만 `verified_opened`를 부여하며,
    다른 입학년도·학기 관측은 참고용 이력(`otherTermObservations`)으로만 표시한다.
  - 시간표 미확인 과목은 unverified 로 유지하며 절대 not_offered_confirmed / 폐강으로 단정하지 않는다.
"""
import argparse
import datetime
import json
import os
import re
import sys
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
NEIS_ENDPOINT = 'https://open.neis.go.kr/hub/hisTimetable'
ROMAN = {'Ⅰ': '1', 'Ⅱ': '2', 'Ⅲ': '3', 'Ⅳ': '4', 'Ⅴ': '5'}
SEMS = ['1-1', '1-2', '2-1', '2-2', '3-1', '3-2']

NON_COURSE_WORDS = (
    '창의적체험활동', '창체', '자율활동', '자치활동', '자율자치', '동아리활동', '동아리',
    '진로활동', '봉사활동', '조례', '종례', '조회', '종회', '점심', '중식', '석식',
    '자습', '자기주도학습', '행사', '토요휴업일', '공휴일', '방학', '시험', '고사',
    '학급활동', '안전교육', '보건교육', '학교스포츠클럽', '스포츠클럽', 'hr',
)


def load_neis_api_key(skip_dotenv=False):
    """환경변수 또는 프로젝트 루트 `.env`에서 NEIS_API_KEY를 안전하게 읽는다."""
    env_key = os.environ.get('NEIS_API_KEY', '').strip()
    if env_key:
        return env_key
    if skip_dotenv or os.environ.get('NEIS_SKIP_DOTENV') == '1':
        return ''
    dotenv_path = os.path.join(BASE, '.env')
    if not os.path.exists(dotenv_path):
        return ''
    try:
        with open(dotenv_path, encoding='utf-8') as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith('#') or '=' not in s:
                    continue
                k, v = s.split('=', 1)
                if k.strip() == 'NEIS_API_KEY':
                    return v.strip().strip('"').strip("'")
    except OSError:
        return ''
    return ''


def clean_neis_subject_name(raw_name):
    """NEIS 시간표 과목명의 [보강]·반/교실 접미 표기를 보수적으로 정제한다. 비과목 슬롯은 None 반환."""
    s = re.sub(r'\s+', ' ', str(raw_name or '')).strip()
    if not s or s in ('-', '.', '·'):
        return None
    # 선행 대괄호 운영 표기 제거 ([보강], [선택], [집중], [공동], [온라인], [방과후], [무학년], [소인수] 등)
    s = re.sub(r'^(?:\[[^\]]{1,12}\]\s*)+', '', s).strip()
    # 후행 선택/반/수준 괄호 표기 제거
    s = re.sub(r'\s*\((?:[A-Za-z]|\d+반|[A-Za-z]\d*반|수준별|심화|보충|선택|교과교실|이동|[가-힣]{1,3}반|\d+군)\)\s*$', '', s).strip()
    s = re.sub(r'^[\d.)]+\s*', '', s).strip()
    if len(s) < 2:
        return None
    compact = re.sub(r'[\s·ㆍ・()\[\]\-]+', '', s).lower()
    if not compact or any(compact == nw or (compact.endswith(nw) and len(compact) <= len(nw) + 2) for nw in NON_COURSE_WORDS):
        return None
    if compact.startswith(('토요휴업', '중간고사', '기말고사', '전국연합', '모의고사', '재량휴업', '개교기념')):
        return None
    return s


def norm_key(s):
    s = re.sub(r'[\s·ㆍ・()\[\]]+', '', str(s or ''))
    for a, b in ROMAN.items():
        s = s.replace(a, b)
    return s.strip()


def infer_cohort_for_observation(ay, grade):
    """일반적인 고교 학년 진행(1->2->3)을 기준으로 입학년도를 계산하고 불명확한 경우 uncertain으로 구분한다."""
    ay_s = str(ay or '').strip()
    gr_s = str(grade or '').strip()
    if ay_s.isdigit() and len(ay_s) == 4 and gr_s.isdigit():
        ay_i = int(ay_s)
        gr_i = int(gr_s)
        if 2000 <= ay_i <= 2100 and gr_i in (1, 2, 3):
            return ay_i - (gr_i - 1), 'standard_progression'
    return None, 'uncertain'


def parse_his_timetable(payload):
    """NEIS hisTimetable JSON 응답에서 학년도·학년·학기·관측일이 보존된 실개설 과목 관측 구조를 추출한다."""
    rows = []
    if isinstance(payload, dict) and isinstance(payload.get('hisTimetable'), list):
        for blk in payload['hisTimetable']:
            if isinstance(blk, dict) and isinstance(blk.get('row'), list):
                rows.extend(blk['row'])
    opened = {}
    for r in rows:
        raw_subj = (r.get('ITRT_CNTNT') or '').strip()
        subj = clean_neis_subject_name(raw_subj)
        if not subj:
            continue
        k = norm_key(subj)
        if not k:
            continue
        entry = opened.setdefault(k, {
            'subjectName': subj,
            'normalizedKey': k,
            'grades': set(),
            'terms': set(),
            'years': set(),
            'sampleDates': set(),
            'obsMap': {},
        })
        if '[' not in subj and len(subj) < len(entry['subjectName']):
            entry['subjectName'] = subj

        ay_s = str(r.get('AY') or '').strip()
        sem_s = str(r.get('SEM') or '').strip()
        gr_s = str(r.get('GRADE') or '').strip()
        ymd_s = str(r.get('ALL_TI_YMD') or '').strip()

        ay_i = int(ay_s) if (ay_s.isdigit() and len(ay_s) == 4) else None
        sem_i = int(sem_s) if sem_s in ('1', '2') else None
        gr_i = int(gr_s) if (gr_s.isdigit() and int(gr_s) in (1, 2, 3)) else None
        inferred_cohort, conf = infer_cohort_for_observation(ay_s, gr_s)

        if ay_i is not None:
            entry['years'].add(str(ay_i))
        if gr_i is not None:
            entry['grades'].add(gr_i)
        if gr_i is not None and sem_i is not None:
            entry['terms'].add(f'{gr_i}-{sem_i}')
        if ymd_s:
            entry['sampleDates'].add(ymd_s)

        obs_key = (ay_i, sem_i, gr_i, inferred_cohort, conf)
        obs = entry['obsMap'].setdefault(obs_key, {
            'ay': ay_i,
            'sem': sem_i,
            'grade': gr_i,
            'inferredCohort': inferred_cohort,
            'cohortConfidence': conf,
            'observedDates': set(),
        })
        if ymd_s:
            obs['observedDates'].add(ymd_s)

    out = {}
    for k, v in opened.items():
        obs_list = []
        for (_ay, _sem, _gr, _coh, _conf), o in sorted(
            v['obsMap'].items(),
            key=lambda kv: (kv[0][0] or 0, kv[0][1] or 0, kv[0][2] or 0, kv[0][4]),
        ):
            obs_list.append({
                'ay': o['ay'],
                'sem': o['sem'],
                'grade': o['grade'],
                'inferredCohort': o['inferredCohort'],
                'cohortConfidence': o['cohortConfidence'],
                'observedDates': sorted(o['observedDates'])[:5],
            })
        out[k] = {
            'subjectName': v['subjectName'],
            'normalizedKey': k,
            'grades': sorted(v['grades']),
            'terms': sorted(v['terms']),
            'years': sorted(v['years']),
            'sampleDates': sorted(v['sampleDates'])[:5],
            'observations': obs_list,
        }
    return out


def merge_opened_items(target_map, new_map):
    """여러 학기·조회기간에서 파싱된 opened 맵을 observations 손실 없이 병합한다."""
    for k, item in (new_map or {}).items():
        cur = target_map.get(k)
        if not cur:
            target_map[k] = {
                'subjectName': item['subjectName'],
                'normalizedKey': k,
                'grades': list(item.get('grades') or []),
                'terms': list(item.get('terms') or []),
                'years': list(item.get('years') or []),
                'sampleDates': list(item.get('sampleDates') or [])[:5],
                'observations': [dict(o, observedDates=list(o.get('observedDates') or [])[:5]) for o in (item.get('observations') or [])],
            }
            continue
        if '[' not in item['subjectName'] and len(item['subjectName']) < len(cur['subjectName']):
            cur['subjectName'] = item['subjectName']
        cur['grades'] = sorted(set(cur.get('grades') or []) | set(item.get('grades') or []))
        cur['terms'] = sorted(set(cur.get('terms') or []) | set(item.get('terms') or []))
        cur['years'] = sorted(set(cur.get('years') or []) | set(item.get('years') or []))
        cur['sampleDates'] = sorted(set(cur.get('sampleDates') or []) | set(item.get('sampleDates') or []))[:5]

        obs_idx = {}
        for o in cur.get('observations') or []:
            ok = (o.get('ay'), o.get('sem'), o.get('grade'), o.get('inferredCohort'), o.get('cohortConfidence'))
            obs_idx[ok] = dict(o, observedDates=set(o.get('observedDates') or []))
        for o in item.get('observations') or []:
            ok = (o.get('ay'), o.get('sem'), o.get('grade'), o.get('inferredCohort'), o.get('cohortConfidence'))
            if ok not in obs_idx:
                obs_idx[ok] = dict(o, observedDates=set(o.get('observedDates') or []))
            else:
                obs_idx[ok]['observedDates'].update(o.get('observedDates') or [])
        cur['observations'] = [
            dict(o, observedDates=sorted(o['observedDates'])[:5])
            for _, o in sorted(obs_idx.items(), key=lambda kv: (kv[0][0] or 0, kv[0][1] or 0, kv[0][2] or 0, kv[0][4] or ''))
        ]
    return target_map


def _parse_cohort_int(cohort_year):
    s = str(cohort_year or '').strip()
    if s.isdigit() and len(s) == 4:
        return int(s)
    return None


def _compact_obs(o, max_dates=2):
    return {
        'ay': o.get('ay'),
        'sem': o.get('sem'),
        'grade': o.get('grade'),
        'inferredCohort': o.get('inferredCohort'),
        'cohortConfidence': o.get('cohortConfidence', 'uncertain'),
        'observedDates': (o.get('observedDates') or [])[:max_dates],
    }


def match_subject_observations(sub, cohort_year, hit, source_label='NEIS hisTimetable', reference_date=None):
    """단일 편제 과목과 NEIS 관측 이력을 입학년도+학년+학기 단위로 엄격 대조한다."""
    ref_date = reference_date or datetime.date.today().isoformat()
    if not hit:
        return {
            'actualClassStatus': 'unverified',
            'actualClassMatchScope': None,
            'actualClassProvenance': None,
            'otherTermObservations': [],
        }

    cohort_int = _parse_cohort_int(cohort_year)
    sub_terms = {
        str(t).strip()
        for t in (sub.get('terms') or [])
        if re.fullmatch(r'[1-3]-[12]', str(t).strip())
    }
    observations = list(hit.get('observations') or [])

    exact_obs = []
    other_obs = []
    for obs in observations:
        ay = obs.get('ay')
        sem = obs.get('sem')
        gr = obs.get('grade')
        inf_coh = obs.get('inferredCohort')
        conf = obs.get('cohortConfidence')
        term_str = f'{gr}-{sem}' if (gr in (1, 2, 3) and sem in (1, 2)) else None
        is_exact = (
            cohort_int is not None
            and bool(sub_terms)
            and conf == 'standard_progression'
            and inf_coh == cohort_int
            and term_str in sub_terms
        )
        if is_exact:
            exact_obs.append(obs)
        else:
            other_obs.append(obs)

    if exact_obs:
        years = sorted({str(o['ay']) for o in exact_obs if o.get('ay') is not None})
        terms = sorted({f"{o['grade']}-{o['sem']}" for o in exact_obs if o.get('grade') in (1, 2, 3) and o.get('sem') in (1, 2)})
        grades = sorted({int(o['grade']) for o in exact_obs if o.get('grade') in (1, 2, 3)})
        dates = sorted({d for o in exact_obs for d in (o.get('observedDates') or [])})[:5]
        return {
            'actualClassStatus': 'verified_opened',
            'actualClassMatchScope': 'exact_cohort_term',
            'actualClassProvenance': {
                'source': source_label,
                'years': years,
                'terms': terms,
                'grades': grades,
                'sampleDates': dates[:3],
                'matchedObservations': [_compact_obs(o, max_dates=3) for o in exact_obs],
                'referenceDate': ref_date,
            },
            'otherTermObservations': [_compact_obs(o, max_dates=2) for o in other_obs[:4]],
        }

    # 입학년도+학기가 불일치하거나 편제 학기/입학년도가 불명확하면 절대 verified_opened 를 부여하지 않는다.
    return {
        'actualClassStatus': 'unverified',
        'actualClassMatchScope': 'reference_other_cohort_or_term' if other_obs else 'unmatched_observation',
        'actualClassProvenance': None,
        'otherTermObservations': [_compact_obs(o, max_dates=2) for o in other_obs[:4]],
    }


def _find_opened_hit(sub, opened_by_key, opened_by_id):
    sid = sub.get('serviceSubjectId')
    if sid and sid in opened_by_id:
        return opened_by_id[sid]
    sk = norm_key(sub.get('name', ''))
    if sk and sk in opened_by_key:
        return opened_by_key[sk]
    return None


def merge_actual_class_status(school_record, opened_map, source_label='NEIS hisTimetable', reference_date=None, master_by_key=None):
    """학교 레코드 과목(기본 편제 및 versions)별로 입학년도+학기 엄격 일치 기반으로 actualClassStatus를 병합한다.

    미확인 또는 타 연도·학기 관측 과목은 `unverified`로 유지하고 `otherTermObservations`에 참고 이력만 보존하며,
    절대 `offeringStatus` 또는 `not_offered_confirmed`를 생성하지 않는다.
    """
    ref_date = reference_date or datetime.date.today().isoformat()
    enriched = json.loads(json.dumps(school_record))

    opened_by_key = {}
    opened_by_id = {}
    for k, item in (opened_map or {}).items():
        opened_by_key[k] = item
        nk = norm_key(item.get('subjectName', ''))
        if nk and nk not in opened_by_key:
            opened_by_key[nk] = item
        if item.get('serviceSubjectId') and item['serviceSubjectId'] not in opened_by_id:
            opened_by_id[item['serviceSubjectId']] = item
        if master_by_key and nk in master_by_key:
            me = master_by_key[nk]
            mid = me.get('serviceSubjectId')
            if mid and mid not in opened_by_id:
                opened_by_id[mid] = item
            canon_k = norm_key(me.get('officialName') or me.get('name') or '')
            if canon_k and canon_k not in opened_by_key:
                opened_by_key[canon_k] = item

    exact_matched_count = 0
    reference_only_count = 0
    cohort_year = enriched.get('cohortYear')

    for sub in enriched.get('subjects') or []:
        hit = _find_opened_hit(sub, opened_by_key, opened_by_id)
        m = match_subject_observations(sub, cohort_year, hit, source_label=source_label, reference_date=ref_date)
        sub['actualClassStatus'] = m['actualClassStatus']
        if m['actualClassMatchScope']:
            sub['actualClassMatchScope'] = m['actualClassMatchScope']
        else:
            sub.pop('actualClassMatchScope', None)
        if m['actualClassProvenance']:
            sub['actualClassProvenance'] = m['actualClassProvenance']
        else:
            sub.pop('actualClassProvenance', None)
        if m['otherTermObservations']:
            sub['otherTermObservations'] = m['otherTermObservations']
        else:
            sub.pop('otherTermObservations', None)

        if m['actualClassStatus'] == 'verified_opened':
            exact_matched_count += 1
        elif m['otherTermObservations']:
            reference_only_count += 1

    # versions(연도별 압축 편제)에도 동일한 입학년도+학기 엄격 매칭 적용
    vdict = enriched.get('_vdict') or []
    versions = enriched.get('versions') or {}
    if isinstance(versions, dict):
        for ver_year, vobj in versions.items():
            if not isinstance(vobj, dict):
                continue
            verified_positions = []
            ref_history_by_pos = {}
            v_exact = 0
            v_ref = 0
            for idx, row in enumerate(vobj.get('subs') or []):
                if isinstance(row, list):
                    pair = vdict[row[0]] if (0 <= (row[0] if len(row) > 0 and isinstance(row[0], int) else -1) < len(vdict)) else ['', '기타']
                    tb = row[2] if len(row) > 2 and isinstance(row[2], int) else 0
                    sub_proxy = {
                        'name': pair[0],
                        'terms': [SEMS[i] for i in range(len(SEMS)) if tb & (1 << i)],
                    }
                    if master_by_key:
                        me = master_by_key.get(norm_key(pair[0]))
                        if me and me.get('serviceSubjectId'):
                            sub_proxy['serviceSubjectId'] = me['serviceSubjectId']
                elif isinstance(row, dict):
                    sub_proxy = row
                else:
                    continue
                hit = _find_opened_hit(sub_proxy, opened_by_key, opened_by_id)
                vm = match_subject_observations(sub_proxy, ver_year, hit, source_label=source_label, reference_date=ref_date)
                if vm['actualClassStatus'] == 'verified_opened':
                    verified_positions.append(idx)
                    v_exact += 1
                elif vm['otherTermObservations']:
                    ref_history_by_pos[str(idx)] = [
                        {
                            'ay': o.get('ay'),
                            'sem': o.get('sem'),
                            'grade': o.get('grade'),
                            'inferredCohort': o.get('inferredCohort'),
                        }
                        for o in vm['otherTermObservations'][:3]
                    ]
                    v_ref += 1
            vobj['neis'] = {
                'referenceDate': ref_date,
                'exactMatchedCount': v_exact,
                'referenceOnlyCount': v_ref,
                'verifiedPositions': verified_positions,
                'refHistoryByPos': ref_history_by_pos,
            }

    enriched['neisMatchSummary'] = {
        'referenceDate': ref_date,
        'exactMatchedCount': exact_matched_count,
        'referenceOnlyCount': reference_only_count,
    }
    return enriched, exact_matched_count


def fetch_live(atpt_code, sd_schul_code, ay, sem, ti_from=None, ti_to=None, skip_dotenv=False):
    api_key = load_neis_api_key(skip_dotenv=skip_dotenv)
    if not api_key:
        print('BLOCKED: NEIS_API_KEY is not set (checked environment and .env). Live NEIS collection skipped.', file=sys.stderr)
        sys.exit(2)
    q = {
        'KEY': api_key,
        'Type': 'json',
        'pIndex': 1,
        'pSize': 1000,
        'ATPT_OFCDC_SC_CODE': atpt_code,
        'SD_SCHUL_CODE': sd_schul_code,
        'AY': ay,
        'SEM': sem,
    }
    if ti_from:
        q['TI_FROM_YMD'] = ti_from
    if ti_to:
        q['TI_TO_YMD'] = ti_to
    url = f'{NEIS_ENDPOINT}?{urllib.parse.urlencode(q)}'
    with urllib.request.urlopen(url, timeout=20) as resp:
        return json.loads(resp.read().decode('utf-8'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fixture', help='오프라인 픽스처 JSON 경로')
    ap.add_argument('--atpt', help='시도교육청코드')
    ap.add_argument('--school-code', help='표준학교코드')
    ap.add_argument('--ay', default=str(datetime.date.today().year))
    ap.add_argument('--sem', default='1')
    ap.add_argument('--ti-from', help='시간표 시작일자(YYYYMMDD)')
    ap.add_argument('--ti-to', help='시간표 종료일자(YYYYMMDD)')
    ap.add_argument('--no-dotenv', action='store_true', help='.env 자동 로드 비활성화(가드 테스트용)')
    args = ap.parse_args()

    if args.fixture:
        payload = json.load(open(args.fixture, encoding='utf-8'))
        opened = parse_his_timetable(payload)
        print(f'FIXTURE_OK: parsed {len(opened)} opened subjects from {args.fixture}')
        return

    if not args.atpt or not args.school_code:
        if not load_neis_api_key(skip_dotenv=args.no_dotenv):
            print('BLOCKED: NEIS_API_KEY environment/.env is not set.', file=sys.stderr)
            sys.exit(2)
        ap.error('--atpt and --school-code required for live mode')

    payload = fetch_live(args.atpt, args.school_code, args.ay, args.sem, args.ti_from, args.ti_to, skip_dotenv=args.no_dotenv)
    opened = parse_his_timetable(payload)
    print(f'LIVE_OK: fetched {len(opened)} opened subjects ({args.ay}-{args.sem})')


if __name__ == '__main__':
    main()
