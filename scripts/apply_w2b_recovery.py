#!/usr/bin/env python3
"""W2-B 복원 적용 — 원문 근거가 확인되는 학교만 data/schools/*.json 에 반영한다.

- 대상: needs_manual 전체 + partial 중 과목 15개 미만
- 원문: build/files_v4/ (기존 수집 캐시 + 2026-12-14 재수집분)
- 규칙: 새 파싱 결과가 (상태·과목 수·학기·학점) 품질에서 기존보다 나을 때만 바꾼다.
        verified 를 partial/needs_manual 로 내리지 않는다. 가짜·추정 값은 넣지 않는다.
결과: build/qa/w2b_apply_log.json, 데이터 파일 갱신
"""
import argparse
import glob
import json
import os
import sys

BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.join(BASE, 'scripts'))
BUILD = os.path.join(BASE, 'build')
QA = os.path.join(BUILD, 'qa')

import recover_schools_v2 as r2  # noqa: E402

# 이번 작업에서 쓰는 원문 디렉터리(기존 수집 캐시 + 재수집분을 한곳에 모아 둔다)
r2.FILES_DIR = os.path.join(BUILD, 'files_v4')


def load_harvest():
    hp = os.path.join(BUILD, 'harvest_v4.json')
    if not os.path.exists(hp):
        hp = os.path.join(BUILD, 'harvest_v4_ref.json')
    harvest = json.load(open(hp, encoding='utf-8'))
    extra = os.path.join(QA, 'w2b_reharvest.json')
    if os.path.exists(extra):
        for sid, rec in json.load(open(extra, encoding='utf-8')).items():
            if rec.get('downloaded'):
                harvest.setdefault(sid, rec)
    return harvest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()

    harvest = load_harvest()
    docs = {}
    id_to_ref = {}
    for p in sorted(glob.glob(os.path.join(BASE, 'data', 'schools', '*.json'))):
        doc = json.load(open(p, encoding='utf-8'))
        docs[p] = doc
        for sc in doc.get('schools', []):
            id_to_ref[sc['id']] = (p, sc)

    targets = []
    for sid, (_p, sc) in id_to_ref.items():
        n = len(sc.get('subjects') or [])
        if sc.get('dataStatus') == 'needs_manual' or (sc.get('dataStatus') == 'partial' and n < 15):
            targets.append(sc)

    log = {}
    transitions = {}
    applied = 0
    for sc in targets:
        sid = sc['id']
        hrec = harvest.get(sid) or {}
        if not hrec.get('downloaded'):
            log[sid] = {'name': sc['name'], 'area': sc['area'], 'outcome': 'no_files',
                        'oldStatus': sc.get('dataStatus'), 'oldSubs': len(sc.get('subjects') or [])}
            continue
        meta = {'id': sid, 'name': sc['name'], 'cohortYear': sc.get('cohortYear'), 'homepage': sc.get('homepage', '')}
        try:
            cand, attempts = r2.parse_best_for_school(hrec, meta)
        except Exception as e:  # noqa: BLE001
            log[sid] = {'name': sc['name'], 'outcome': 'parse_error', 'error': f'{type(e).__name__}: {str(e)[:120]}'}
            continue
        old_q = r2.school_quality_tuple(sc)
        new_q = r2.school_quality_tuple(cand) if cand else (-1,)
        rec = {'name': sc['name'], 'area': sc['area'], 'oldStatus': sc.get('dataStatus'),
               'oldSubs': len(sc.get('subjects') or []), 'attempts': attempts}
        if not cand:
            rec['outcome'] = 'no_candidate'
            log[sid] = rec
            continue
        # 보수 규칙: 인식된 과목 중 학기 귀속이 확인된 비율이 60% 미만이면 verified 로 두지 않는다
        subs_all = cand['subjects']
        with_terms = sum(1 for s in subs_all if s.get('terms'))
        if cand['dataStatus'] == 'verified' and subs_all and with_terms / len(subs_all) < 0.6:
            cand['dataStatus'] = 'partial'
            cand['reason'] = ('편제표 일부만 인식(과목 %d개 중 학기 귀속 확인 %d개) — 전체 표를 읽지 못함'
                              % (len(subs_all), with_terms))
        rec.update({'newStatus': cand['dataStatus'], 'newSubs': len(cand['subjects']),
                    'newCredits': sum(1 for s in cand['subjects'] if s.get('creditConfirmed')),
                    'newTerms': sum(1 for s in cand['subjects'] if s.get('terms')),
                    'cohort': cand.get('cohortYear'), 'format': cand.get('parseFormat'),
                    'sourceFile': cand.get('sourceFile'), 'reason': cand.get('reason')})
        # 품질이 나아졌고, verified 를 낮추지 않으며, 쓸 만한 과목 수를 갖춘 경우만 반영
        usable = len(cand['subjects']) >= 15 and sum(1 for s in cand['subjects'] if s.get('terms')) >= 5
        keep_rank = {'verified': 2, 'partial': 1, 'needs_manual': 0}
        if (new_q > old_q and usable
                and keep_rank.get(cand['dataStatus'], 0) >= keep_rank.get(sc.get('dataStatus'), 0)
                and sc.get('dataStatus') != 'verified'):
            rec['outcome'] = 'applied'
            transitions[f"{sc.get('dataStatus')}->{cand['dataStatus']}"] = transitions.get(
                f"{sc.get('dataStatus')}->{cand['dataStatus']}", 0) + 1
            applied += 1
            if a.apply:
                sc['dataStatus'] = cand['dataStatus']
                sc['cohortYear'] = cand['cohortYear']
                sc['parseFormat'] = cand['parseFormat']
                sc['sourceFile'] = cand['sourceFile']
                sc['reason'] = cand['reason']
                sc['subjects'] = cand['subjects']
                sc['coverageScope'] = r2._aud_mod.compute_coverage_scope(sc)
                sc['groupExtractionStatus'] = r2._aud_mod.compute_group_extraction_status(sc)
                sc.pop('reasonCode', None)
                sc.pop('reasonSummary', None)
        else:
            rec['outcome'] = 'kept_existing'
        log[sid] = rec

    with open(os.path.join(QA, 'w2b_apply_log.json'), 'w', encoding='utf-8') as f:
        json.dump(log, f, ensure_ascii=False, indent=1)
    print(f'targets={len(targets)} applied={applied} transitions={transitions}')

    if a.apply:
        for p, doc in docs.items():
            with open(p + '.tmp', 'w', encoding='utf-8') as f:
                json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
            os.replace(p + '.tmp', p)
        print('data/schools/*.json updated')


if __name__ == '__main__':
    main()
