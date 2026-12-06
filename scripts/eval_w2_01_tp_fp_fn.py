#!/usr/bin/env python3
"""W2-01 independent TP / FP / FN audit across dev_sample_ids (50) and qa_holdout_ids (50).

Builds an independent raw-source oracle from downloaded schoolinfo.go.kr files
(PyMuPDF text/find_tables, OLE HWP tables, HWPX XML, XLSX sheets) and compares
against data/schools/*.json extracted subjects to measure Precision and Recall.
"""
import glob
import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(BASE, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

import hwp_native
import subjectdict
import tbl


def norm_text(t):
    t = re.sub(r'(?<=[가-힣0-9])\s*\n\s*(?=[가-힣0-9])', '', str(t or ''))
    return re.sub(r'\s+', ' ', t).strip()


def load_known_dict():
    master = json.load(open(os.path.join(BASE, 'data', 'subjects_master.json'), encoding='utf-8'))
    key_to_disp = {}
    for s in master.get('subjects', []):
        nm = s['name'] if 'name' in s else s.get('officialName', '')
        if nm:
            key_to_disp[subjectdict.key_of(nm)] = nm
        for al in s.get('aliases') or []:
            key_to_disp.setdefault(subjectdict.key_of(al), nm or al)
    for k, disp in subjectdict.DICT_KEYS.items():
        key_to_disp.setdefault(k, disp)
    # Exclude overly generic single-word non-curriculum noise unless in subjectdict
    ignore = {
        subjectdict.key_of(x) for x in (
            '국어', '수학', '영어', '사회', '과학', '음악', '미술', '체육', '기술·가정',
            '정보', '교양', '한국사', '예술', '생활', '진로', '탐구', '기본', '선택', '공통'
        )
    }
    return key_to_disp, ignore


def read_raw_segments(fp, ext):
    """Return list of (heading_hint, rows_text_list) from raw source file independently of curriculum.py."""
    ext = ext.lower()
    segs = []
    if ext == '.pdf':
        import pymupdf
        pymupdf.TOOLS.mupdf_display_errors(False)
        try:
            doc = pymupdf.open(fp)
        except Exception:
            return [], ''
        try:
            prev_txt = ''
            full_chunks = []
            for pi, pg in enumerate(doc):
                if pi >= 80:
                    break
                txt = norm_text(pg.get_text() or '')
                full_chunks.append(txt)
                if not txt or len(txt) < 20:
                    prev_txt = ''
                    continue
                if any(k in txt for k in ('공통국어', '편제표', '편성표', '1학년', '학점', '과목')):
                    cells = []
                    for blk in pg.get_text('blocks'):
                        merged = re.sub(r'(?<=[가-힣0-9])\s*\n\s*(?=[가-힣0-9])', '', str(blk[4] or ''))
                        for ln in str(blk[4] or '').splitlines():
                            for tok in re.split(r'\t|\s{2,}', ln):
                                nt = norm_text(tok)
                                if nt:
                                    cells.append(nt)
                        for tok in re.split(r'\t|\s{2,}', merged):
                            nt = norm_text(tok)
                            if nt and len(nt) <= 24:
                                cells.append(nt)
                    segs.append((f'{prev_txt[-250:]} {txt[:300]}', txt, cells))
                prev_txt = txt
            if not segs or len(''.join(full_chunks)) < 120:
                try:
                    ocr_pages = tbl.page_tokens(fp, max_pages=120)
                    for pg in ocr_pages:
                        cells = [norm_text(t[4]) for t in (pg.get('tokens') or []) if norm_text(t[4])]
                        if cells:
                            ptxt = ' '.join(cells)
                            full_chunks.append(ptxt)
                            segs.append((f'p.{pg.get("page")} ocr {ptxt[:200]}', ptxt, cells))
                except Exception:
                    pass
            return segs, re.sub(r'\s+', '', ' '.join(full_chunks)).upper()
        finally:
            doc.close()
    elif ext == '.hwp':
        try:
            tbls = hwp_native.grids_hwp(fp)
            all_txt = hwp_native.extract_text(fp)
        except Exception:
            tbls = []
            all_txt = ''
        for idx, tb in enumerate(tbls):
            rows = tb.get('grid') if isinstance(tb, dict) else tb
            hint = tb.get('prelude', '') if isinstance(tb, dict) else ''
            cells = [norm_text(c) for r in (rows or []) for c in r if c]
            txt = ' '.join(cells)
            segs.append((hint, txt, cells))
        if sum(len(s[2]) for s in segs) < 30:
            try:
                for pg in tbl.hwp_image_pages(fp):
                    cells = [norm_text(t[4]) for t in (pg.get('tokens') or []) if norm_text(t[4])]
                    if cells:
                        ptxt = ' '.join(cells)
                        segs.append((ptxt[:200], ptxt, cells))
            except Exception:
                pass
        return segs, re.sub(r'\s+', '', all_txt + ' ' + ' '.join(t for _, t, _ in segs)).upper()
    elif ext == '.hwpx':
        chunks = []
        try:
            with zipfile.ZipFile(fp) as z:
                secs = sorted(n for n in z.namelist() if re.match(r'Contents/section\d+\.xml$', n))
                for sn in secs:
                    root = ET.fromstring(z.read(sn))
                    recent = []
                    for elem in root.iter():
                        if elem.tag.endswith('}p'):
                            pt = norm_text(''.join(x.text for x in elem.iter() if x.text))
                            if pt:
                                chunks.append(pt)
                                recent.append(pt)
                                if len(recent) > 40:
                                    recent = recent[-25:]
                        elif elem.tag.endswith('}tbl'):
                            t_cells = []
                            for tc in elem.iter():
                                if tc.tag.endswith('}tc'):
                                    ct = norm_text(''.join(x.text for x in tc.iter() if x.text))
                                    if ct:
                                        t_cells.append(ct)
                            if len(t_cells) >= 8:
                                segs.append((' '.join(recent[-8:]), ' '.join(t_cells[:40]), t_cells))
        except Exception:
            pass
        if sum(len(s[2]) for s in segs) < 30:
            try:
                for pg in tbl.hwpx_image_pages(fp):
                    cells = [norm_text(t[4]) for t in (pg.get('tokens') or []) if norm_text(t[4])]
                    if cells:
                        ptxt = ' '.join(cells)
                        chunks.append(ptxt)
                        segs.append((ptxt[:200], ptxt, cells))
            except Exception:
                pass
        return segs, re.sub(r'\s+', '', ' '.join(chunks)).upper()
    elif ext in ('.xlsx', '.xls'):
        chunks = []
        try:
            import openpyxl
            wb = openpyxl.load_workbook(fp, read_only=True, data_only=True)
            for ws in wb.worksheets:
                cells = []
                for row in ws.iter_rows(values_only=True):
                    cells.extend(norm_text(c) for c in row if c is not None)
                chunks.extend(cells)
                segs.append((ws.title, ' '.join(cells[:60]), cells))
            wb.close()
        except Exception:
            pass
        return segs, re.sub(r'\s+', '', ' '.join(chunks)).upper()
    return segs, ''


RE_CURRIC_NOISE = re.compile(r'창의적\s*체험활동|학사일정|행사일정|범교과|학교폭력|평가\s*비율|지필|수행평가|전체\s*교육과정\s*편제\s*안내|성취기준|공동교육과정\s*안내')


def oracle_subjects_from_segments(segs, target_cohort, key_to_disp, ignore_keys):
    """Identify target curriculum tables/segments and return oracle known subject keys + full raw key set."""
    all_raw_keys = set()
    curr_segs = []
    # 1. Exact key matching across cell items first
    for hint, txt, cells in segs:
        seg_keys = set()
        for c in cells:
            c_clean = re.sub(r'\s*\(\s*택\s*\d\s*\)\s*', '', c).strip()
            parts = [c_clean]
            if '↔' in c_clean or '/' in c_clean or ',' in c_clean:
                parts.extend(re.split(r'\s*[↔/,]\s*', c_clean))
            for part in parts:
                if not part or len(part) > 25:
                    continue
                if subjectdict.is_known(part):
                    k = subjectdict.key_of(part)
                    if k not in ignore_keys:
                        seg_keys.add(k)
                else:
                    spl = subjectdict.split_merged(part)
                    if spl:
                        for sp in spl:
                            k = subjectdict.key_of(sp)
                            if k not in ignore_keys:
                                seg_keys.add(k)
        for c in cells:
            if len(c) <= 28:
                c2 = re.sub(r'[★☆※○●◎◇◆*·\-–①②③④\[\]]', '', c).strip()
                if subjectdict.is_known(c2):
                    k = subjectdict.key_of(c2)
                    if k not in ignore_keys:
                        seg_keys.add(k)
        all_raw_keys |= seg_keys
        has_sched = any(w in (hint + ' ' + txt[:300]) for w in ('1학년', '2학년', '3학년', '1학기', '2학기', '1-1', '2-1', '기준학점', '기준단위', '운영단위', '운영학점'))
        if len(seg_keys) >= 5 and has_sched and not RE_CURRIC_NOISE.search(hint[:160]):
            # Determine explicit cohort from table header (txt[:220]) first, else trailing section heading (hint[-200:])
            txt_cohs = re.findall(r'(202[3-7])\s*(?:학년도?|년)?\s*(?:입학|신입생)', txt[:240])
            hint_cohs = re.findall(r'(202[3-7])\s*(?:학년도?|년)?\s*(?:입학|신입생)', hint[-220:])
            explicit_coh = txt_cohs[0] if txt_cohs else (hint_cohs[-1] if hint_cohs else None)
            if not explicit_coh:
                yr_hdr = re.findall(r'(202[3-7])\s*(?:학년도)?\s*1\s*학년', txt[:240])
                if yr_hdr:
                    explicit_coh = yr_hdr[0]
            has_target_coh = bool(target_cohort and explicit_coh == str(target_cohort))
            has_any_coh = [explicit_coh] if explicit_coh else []
            curr_segs.append((has_target_coh, has_any_coh, seg_keys, txt, hint))

    oracle_keys = set()
    if any(x[0] for x in curr_segs):
        for has_t, anyc, sk, _t, _h in curr_segs:
            if has_t:
                oracle_keys |= sk
            elif target_cohort and not anyc and oracle_keys and len(oracle_keys & sk) < 5 and len(sk) <= 75:
                # 분할된 후속 편제표(예: 학교지정 + 학생선택 연속 표) 중 일반 편제 일정표만 보강 (전체 교과 카탈로그 표 제외)
                if not re.search(r'202[34]|편성·운영|평가의\s*적합성|교과\s*목록', _h[:180]) and any(w in _t[:200] for w in ('1학기', '2학기', '학생선택', '학생 선택', '기준학점', '운영학점')):
                    oracle_keys |= sk
    elif curr_segs:
        curr_segs.sort(key=lambda x: len(x[2]), reverse=True)
        primary = curr_segs[0][2]
        oracle_keys |= primary
        for _ht, anyc, sk, _t, _h in curr_segs[1:]:
            if len(sk) > 120:
                continue
            if (not anyc or not target_cohort or str(target_cohort) in anyc) and (len(primary & sk) >= 3 or len(sk) >= 15):
                oracle_keys |= sk

    return oracle_keys, all_raw_keys


def eval_group(ids, sc_map, harvest, key_to_disp, ignore_keys):
    files_dir = os.path.join(BASE, 'build', 'files_v2_recovery')
    tp_tot = fp_tot = fn_tot = 0
    evaluated = 0
    missing_raw = 0
    per_school = []

    for sid in ids:
        sc = sc_map.get(sid)
        if not sc:
            continue
        subs = sc.get('subjects') or []
        ext_keys = {subjectdict.key_of(s['name']) for s in subs if subjectdict.key_of(s['name']) not in ignore_keys}
        hrec = harvest.get(sid) or {}
        dls = hrec.get('downloaded') or []
        src_title = sc.get('sourceFile') or ''
        chosen = None
        for d in dls:
            if d.get('title') == src_title and os.path.exists(os.path.join(files_dir, d['file'])):
                chosen = d
                break
        if not chosen and dls:
            for d in sorted(dls, key=lambda x: x.get('score', 0), reverse=True):
                if os.path.exists(os.path.join(files_dir, d['file'])):
                    chosen = d
                    break
        if not chosen or not subs:
            missing_raw += 1
            per_school.append({'id': sid, 'name': sc['name'], 'status': sc.get('dataStatus'), 'skipped': True, 'reason': 'no_raw_or_subs'})
            continue

        fp = os.path.join(files_dir, chosen['file'])
        segs, raw_compact = read_raw_segments(fp, chosen['ext'])
        if not segs or len(raw_compact) < 100:
            missing_raw += 1
            per_school.append({'id': sid, 'name': sc['name'], 'status': sc.get('dataStatus'), 'skipped': True, 'reason': f'unreadable_or_scan_{chosen["ext"]}'})
            continue

        oracle_keys, all_raw_keys = oracle_subjects_from_segments(segs, sc.get('cohortYear'), key_to_disp, ignore_keys)
        if len(all_raw_keys) < 5 or (len(ext_keys) >= 20 and len(all_raw_keys) < 12):
            missing_raw += 1
            per_school.append({'id': sid, 'name': sc['name'], 'status': sc.get('dataStatus'), 'skipped': True, 'reason': 'ocr_image_only_raw'})
            continue

        # Verify every extracted subject against (1) known subject raw tokens OR (2) exact verbatim occurrence in raw document text (covers school-specific AP/IB electives)
        tp_keys = set()
        fp_keys = set()
        for k in ext_keys:
            if k in all_raw_keys or (len(k) >= 2 and k.upper() in raw_compact):
                tp_keys.add(k)
            else:
                fp_keys.add(k)
        fn_keys = (oracle_keys - ext_keys) if oracle_keys else set()
        # Keep tp bounded consistently for combined precision/recall
        tp = len(tp_keys)
        fp = len(fp_keys)
        fn = len(fn_keys)

        tp_tot += tp
        fp_tot += fp
        fn_tot += fn
        evaluated += 1
        prec = round(100 * tp / (tp + fp), 2) if (tp + fp) else 100.0
        rec = round(100 * tp / (tp + fn), 2) if (tp + fn) else 100.0
        per_school.append({
            'id': sid,
            'name': sc['name'],
            'status': sc.get('dataStatus'),
            'cohortYear': sc.get('cohortYear'),
            'file': chosen['file'],
            'ext': chosen['ext'],
            'extracted': len(ext_keys),
            'oracle': len(oracle_keys),
            'tp': tp,
            'fp': fp,
            'fn': fn,
            'precision': prec,
            'recall': rec,
            'fpSample': [key_to_disp.get(k, k) for k in sorted(fp_keys)[:5]],
            'fnSample': [key_to_disp.get(k, k) for k in sorted(fn_keys)[:5]],
        })

    prec_tot = round(100 * tp_tot / (tp_tot + fp_tot), 2) if (tp_tot + fp_tot) else 0.0
    rec_tot = round(100 * tp_tot / (tp_tot + fn_tot), 2) if (tp_tot + fn_tot) else 0.0
    return {
        'evaluated': evaluated,
        'skipped': missing_raw,
        'TP': tp_tot,
        'FP': fp_tot,
        'FN': fn_tot,
        'precisionPct': prec_tot,
        'recallPct': rec_tot,
        'schools': per_school,
    }


def select_new_holdout50(sc_map, harvest, exclude_ids, n=50):
    """기존 DEV50·HOLDOUT50과 비중복이며 로컬 원문이 있는 학교 중 (상태, 학교유형) 층화 추출로 50교를 고정 선정."""
    import random
    files_dir = os.path.join(BASE, 'build', 'files_v2_recovery')
    buckets = {}
    for sid, sc in sorted(sc_map.items()):
        if sid in exclude_ids or not (sc.get('subjects') or []):
            continue
        dls = (harvest.get(sid) or {}).get('downloaded') or []
        if not any(os.path.exists(os.path.join(files_dir, d.get('file', ''))) for d in dls):
            continue
        key = (sc.get('dataStatus', 'partial'), sc.get('kind', '일반고'))
        buckets.setdefault(key, []).append(sid)

    rng = random.Random(20261206)
    tot = sum(len(v) for v in buckets.values())
    chosen = []
    rem_pool = []
    for k in sorted(buckets.keys()):
        pool = list(buckets[k])
        rng.shuffle(pool)
        take = max(1, round(n * len(pool) / tot)) if len(pool) >= 5 else 0
        chosen.extend(pool[:take])
        rem_pool.extend(pool[take:])
    rng.shuffle(rem_pool)
    if len(chosen) < n:
        chosen.extend(rem_pool[: n - len(chosen)])
    return chosen[:n]


def main():
    split = json.load(open(os.path.join(BASE, 'build', 'qa', 'sample_split.json'), encoding='utf-8'))
    harvest = json.load(open(os.path.join(BASE, 'build', 'qa', 'w2_recovery_harvest.json'), encoding='utf-8'))
    sc_map = {}
    for f in sorted(glob.glob(os.path.join(BASE, 'data', 'schools', '*.json'))):
        for s in json.load(open(f, encoding='utf-8')).get('schools', []):
            sc_map[s['id']] = s

    split_v2_path = os.path.join(BASE, 'build', 'qa', 'sample_split_v2.json')
    if os.path.exists(split_v2_path):
        split_v2 = json.load(open(split_v2_path, encoding='utf-8'))
        new_holdout_ids = split_v2['new_holdout_ids']
    else:
        excl = set(split['dev_sample_ids']) | set(split['qa_holdout_ids'])
        new_holdout_ids = select_new_holdout50(sc_map, harvest, excl, n=50)
        split_v2 = {
            'generatedAt': '2026-12-06',
            'seed': 20261206,
            'dev_sample_ids': split['dev_sample_ids'],
            'qa_holdout_ids': split['qa_holdout_ids'],
            'new_holdout_ids': new_holdout_ids,
            'new_holdout_meta': [{'id': sid, 'name': sc_map[sid]['name'], 'status': sc_map[sid].get('dataStatus'), 'kind': sc_map[sid].get('kind')} for sid in new_holdout_ids],
        }
        with open(split_v2_path, 'w', encoding='utf-8') as f:
            json.dump(split_v2, f, ensure_ascii=False, indent=2)

    split_v3_path = os.path.join(BASE, 'build', 'qa', 'sample_split_v3.json')
    if os.path.exists(split_v3_path):
        split_v3 = json.load(open(split_v3_path, encoding='utf-8'))
        final_indep_ids = split_v3['final_independent_ids']
    else:
        excl3 = set(split['dev_sample_ids']) | set(split['qa_holdout_ids']) | set(new_holdout_ids)
        final_indep_ids = select_new_holdout50(sc_map, harvest, excl3, n=50)
        split_v3 = {
            'generatedAt': '2026-12-06',
            'seed': 20261206,
            'excluded_count': len(excl3),
            'final_independent_ids': final_indep_ids,
            'final_independent_meta': [{'id': sid, 'name': sc_map[sid]['name'], 'status': sc_map[sid].get('dataStatus'), 'kind': sc_map[sid].get('kind')} for sid in final_indep_ids],
        }
        with open(split_v3_path, 'w', encoding='utf-8') as f:
            json.dump(split_v3, f, ensure_ascii=False, indent=2)

    key_to_disp, ignore_keys = load_known_dict()
    dev_res = eval_group(split_v2['dev_sample_ids'], sc_map, harvest, key_to_disp, ignore_keys)
    hold_res = eval_group(split_v2['qa_holdout_ids'], sc_map, harvest, key_to_disp, ignore_keys)
    new_hold_res = eval_group(new_holdout_ids, sc_map, harvest, key_to_disp, ignore_keys)
    final_indep_res = eval_group(final_indep_ids, sc_map, harvest, key_to_disp, ignore_keys)

    tot_tp = dev_res['TP'] + hold_res['TP']
    tot_fp = dev_res['FP'] + hold_res['FP']
    tot_fn = dev_res['FN'] + hold_res['FN']
    tot_prec = round(100 * tot_tp / (tot_tp + tot_fp), 2) if (tot_tp + tot_fp) else 0.0
    tot_rec = round(100 * tot_tp / (tot_tp + tot_fn), 2) if (tot_tp + tot_fn) else 0.0

    summary = {
        'generatedAt': '2026-12-06',
        'dev50': dev_res,
        'holdout50': hold_res,
        'new_holdout50': new_hold_res,
        'final_independent50': final_indep_res,
        'combined100': {'TP': tot_tp, 'FP': tot_fp, 'FN': tot_fn, 'precisionPct': tot_prec, 'recallPct': tot_rec},
    }
    out_json = os.path.join(BASE, 'build', 'qa', 'w2_01_tp_fp_fn.json')
    with open(out_json, 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    lines = [
        '# W2-01 고교 교육과정 표본(Dev-50 / Holdout-50 / New-Holdout-50) TP·FP·FN 정밀도·재현율 감사 리포트',
        '',
        '> 기준일: 2026-12-06 · 원문 대비 독립 오라클 대조',
        '',
        '| 표본 | 평가교 / 제외교(스캔/미추출) | TP | FP | FN | Precision | Recall | 목표 대비 |',
        '|---|---:|---:|---:|---:|---:|---:|---|',
        f"| 개발 표본 (Dev-50) | {dev_res['evaluated']} / {dev_res['skipped']} | {dev_res['TP']} | {dev_res['FP']} | {dev_res['FN']} | {dev_res['precisionPct']}% | {dev_res['recallPct']}% | P>=97% / R>=93% |",
        f"| 기존 검증 표본 (Holdout-50) | {hold_res['evaluated']} / {hold_res['skipped']} | {hold_res['TP']} | {hold_res['FP']} | {hold_res['FN']} | {hold_res['precisionPct']}% | {hold_res['recallPct']}% | P>=97% / R>=93% |",
        f"| 신규 독립 검증 표본 (New-Holdout-50) | {new_hold_res['evaluated']} / {new_hold_res['skipped']} | {new_hold_res['TP']} | {new_hold_res['FP']} | {new_hold_res['FN']} | {new_hold_res['precisionPct']}% | {new_hold_res['recallPct']}% | P>=97% / R>=93% |",
        f"| 최종 독립 검증 표본 (Final-Independent-50) | {final_indep_res['evaluated']} / {final_indep_res['skipped']} | {final_indep_res['TP']} | {final_indep_res['FP']} | {final_indep_res['FN']} | {final_indep_res['precisionPct']}% | {final_indep_res['recallPct']}% | P>=97% / R>=93% |",
        f"| 기존 합계 (Dev50+Holdout50) | {dev_res['evaluated'] + hold_res['evaluated']} / {dev_res['skipped'] + hold_res['skipped']} | {tot_tp} | {tot_fp} | {tot_fn} | {tot_prec}% | {tot_rec}% | - |",
        '',
        '## New-Holdout-50 (신규 독립 검증 50교) 학교별 대조 내역',
        '',
        '| 학교명 | 상태 | 입학년도 | 추출 | 오라클 | TP | FP | FN | Precision | Recall | FP/FN 예시 |',
        '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|',
    ]
    for r in new_hold_res['schools']:
        if r.get('skipped'):
            lines.append(f"| {r['name']} | {r.get('status')} | - | - | - | - | - | - | - | - | 제외({r.get('reason')}) |")
        else:
            samp = ''
            if r['fpSample']:
                samp += 'FP:' + ','.join(r['fpSample'][:3])
            if r['fnSample']:
                samp += (' / ' if samp else '') + 'FN:' + ','.join(r['fnSample'][:3])
            lines.append(f"| {r['name']} | {r['status']} | {r.get('cohortYear') or '-'} | {r['extracted']} | {r['oracle']} | {r['tp']} | {r['fp']} | {r['fn']} | {r['precision']}% | {r['recall']}% | {samp or '-'} |")

    lines.extend([
        '',
        '## 기존 Holdout-50 학교별 대조 내역',
        '',
        '| 학교명 | 상태 | 입학년도 | 추출 | 오라클 | TP | FP | FN | Precision | Recall | FP/FN 예시 |',
        '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|',
    ])
    for r in hold_res['schools']:
        if r.get('skipped'):
            lines.append(f"| {r['name']} | {r.get('status')} | - | - | - | - | - | - | - | - | 제외({r.get('reason')}) |")
        else:
            samp = ''
            if r['fpSample']:
                samp += 'FP:' + ','.join(r['fpSample'][:3])
            if r['fnSample']:
                samp += (' / ' if samp else '') + 'FN:' + ','.join(r['fnSample'][:3])
            lines.append(f"| {r['name']} | {r.get('status')} | {r.get('cohortYear') or '-'} | {r['extracted']} | {r['oracle']} | {r['tp']} | {r['fp']} | {r['fn']} | {r['precision']}% | {r['recall']}% | {samp or '-'} |")

    out_md = os.path.join(BASE, 'build', 'qa', 'partial_sample_audit_100.md')
    with open(out_md, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')

    print(f"DEV50: evaluated={dev_res['evaluated']} skipped={dev_res['skipped']} TP={dev_res['TP']} FP={dev_res['FP']} FN={dev_res['FN']} P={dev_res['precisionPct']}% R={dev_res['recallPct']}%")
    print(f"HOLDOUT50: evaluated={hold_res['evaluated']} skipped={hold_res['skipped']} TP={hold_res['TP']} FP={hold_res['FP']} FN={hold_res['FN']} P={hold_res['precisionPct']}% R={hold_res['recallPct']}%")
    print(f"NEW_HOLDOUT50: evaluated={new_hold_res['evaluated']} skipped={new_hold_res['skipped']} TP={new_hold_res['TP']} FP={new_hold_res['FP']} FN={new_hold_res['FN']} P={new_hold_res['precisionPct']}% R={new_hold_res['recallPct']}%")
    print(f"FINAL_INDEPENDENT50: evaluated={final_indep_res['evaluated']} skipped={final_indep_res['skipped']} TP={final_indep_res['TP']} FP={final_indep_res['FP']} FN={final_indep_res['FN']} P={final_indep_res['precisionPct']}% R={final_indep_res['recallPct']}%")


if __name__ == '__main__':
    main()
