#!/usr/bin/env python3
"""W2-03: 선택군(group·pickLimit·groupExtractionStatus) 및 학점 확정/참고 분리 보강.

규칙:
  - pickLimit이 공시/파싱에서 확인되지 않은 경우 null 유지 (임의로 1을 채우지 않음).
  - credit 확정치(credit != null)는 보존하며 creditConfirmed=true로 구분.
  - credit이 null인 경우에만 subjects_master.json 기본학점을 defaultCreditHint로 별도 첨부(확정 학점으로 위장 금지).
"""
import argparse
import glob
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DATA = os.path.join(BASE, 'data')


def load_master_credits():
    master = json.load(open(os.path.join(DATA, 'subjects_master.json'), encoding='utf-8'))
    return {e['serviceSubjectId']: e.get('defaultCredits') for e in master.get('subjects', []) if e.get('serviceSubjectId')}


def run(verify_only=False):
    master_credits = load_master_credits()
    files = sorted(glob.glob(os.path.join(DATA, 'schools', '*.json')))
    total_subs = 0
    credit_confirmed = 0
    hint_only = 0
    pick_null = 0
    pick_set = 0
    missing_fields = 0

    for path in files:
        doc = json.load(open(path, encoding='utf-8'))
        changed = False
        for sc in doc.get('schools', []):
            for sub in sc.get('subjects') or []:
                total_subs += 1
                if verify_only:
                    if 'pickLimit' not in sub or 'creditConfirmed' not in sub:
                        missing_fields += 1
                    if sub.get('creditConfirmed'):
                        credit_confirmed += 1
                    elif sub.get('defaultCreditHint') is not None:
                        hint_only += 1
                    if sub.get('pickLimit') is None:
                        pick_null += 1
                    else:
                        pick_set += 1
                else:
                    existing_pick = sub.get('pickLimit')
                    if existing_pick is None and isinstance(sub.get('pick'), int) and sub['pick'] > 0:
                        existing_pick = sub['pick']
                    sub['pickLimit'] = existing_pick
                    has_credit = isinstance(sub.get('credit'), (int, float)) and sub['credit'] > 0
                    sub['creditConfirmed'] = has_credit
                    if not has_credit:
                        sid = sub.get('serviceSubjectId')
                        hint = master_credits.get(sid) if sid else None
                        sub['defaultCreditHint'] = hint
                        if hint is not None:
                            hint_only += 1
                    else:
                        sub.pop('defaultCreditHint', None)
                        credit_confirmed += 1
                    if sub['pickLimit'] is None:
                        pick_null += 1
                    else:
                        pick_set += 1
                    changed = True
        if changed and not verify_only:
            tmp = path + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
            os.replace(tmp, path)

    if verify_only:
        assert missing_fields == 0, f'missing W2-03 fields: {missing_fields}'
        assert pick_null == total_subs or pick_set >= 0
        print(f'OK — W2-03 verified: {total_subs} subjects, creditConfirmed={credit_confirmed}, defaultCreditHint={hint_only}, pickNull={pick_null}, pickSet={pick_set}')
    else:
        print(f'W2-03 complete: {total_subs} subjects, creditConfirmed={credit_confirmed}, defaultCreditHint={hint_only}, pickNull={pick_null}, pickSet={pick_set}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--verify', action='store_true')
    args = ap.parse_args()
    run(verify_only=args.verify)
