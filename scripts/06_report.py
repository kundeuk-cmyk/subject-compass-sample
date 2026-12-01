#!/usr/bin/env python3
"""PARSE_REPORT.md 생성 — 수집·파싱 결과를 정확한 수치로 남긴다."""
import json, os
from collections import Counter, defaultdict

BASE = os.path.dirname(os.path.abspath(__file__)) + '/..'
OUT = os.path.join(BASE, 'build')
REPO = os.path.dirname(os.path.abspath(__file__)) + '/..'

schools = json.load(open(os.path.join(OUT, 'schools_parsed.json')))
unis = json.load(open(os.path.join(REPO, 'data', 'universities.json')))
uni_meta = unis['meta']

st = Counter(s['dataStatus'] for s in schools)
dist = Counter((s['area'], s['district']) for s in schools)
kinds = Counter(s['subkind'] for s in schools)
fmt = Counter(s.get('parseFormat') or 'none' for s in schools)
cohort = Counter(str(s.get('cohortYear')) for s in schools)

needs = [s for s in schools if s['dataStatus'] == 'needs_manual']
partial = [s for s in schools if s['dataStatus'] == 'partial']
verified = [s for s in schools if s['dataStatus'] == 'verified']

subj_counts = [len(s['subjects']) for s in schools]
avg = round(sum(subj_counts) / len(subj_counts), 1) if subj_counts else 0

L = []
L.append('# 과목나침반 — 공시 자료 수집·파싱 결과 보고서\n')
L.append('> 생성 스크립트: `scripts/01_schools.py` → `01b_verify_general.py` → `02b_harvest_files.py` → `03_parse_schools.py` → `05_build_data.py`\n')
L.append('> 이 문서는 저장소에 함께 올라가는 **정직성 기록**입니다. 자동 인식이 안 된 학교를 ‘성공’으로 섞지 않았습니다.\n')

L.append('## 1. 수집 범위와 결과 요약\n')
L.append('| 항목 | 값 |')
L.append('|---|---|')
L.append(f'| 대상 학교 | **{len(schools)}개교** |')
L.append(f'| · 공시 편제표에서 과목 확인 (`verified`) | **{st["verified"]}개교** |')
L.append(f'| · 부분 확인 (`partial`) | **{st["partial"]}개교** |')
L.append(f'| · 직접 확인 필요 (`needs_manual`) | **{st["needs_manual"]}개교** |')
L.append(f'| 학교당 확인 과목 수 | 평균 {avg}개 (최소 {min(subj_counts)} · 최대 {max(subj_counts)}) |')
parsed_unis = [u for u in unis['universities'] if u.get('status') not in ('unspecified', 'not_parsed')]
L.append(f'| 대학 | **{len(parsed_unis)}개 대학 · {sum(len(u["units"]) for u in parsed_unis)}개 모집단위** |')
L.append(f'| 권장과목 미지정 대학 | {len(uni_meta["unspecified"])}개 (목록에 표시) |')
L.append(f'| 자료집 상세표 미수록 대학 | {len(uni_meta["notParsed"])}개 (목록에 표시) |')
L.append('')

L.append('### 지역·유형별 분포\n')
L.append('| 구분 | 학교 수 |')
L.append('|---|---|')
for (area, d), n in sorted(dist.items(), key=lambda kv: (-kv[1], kv[0])):
    L.append(f'| {area} · {d} | {n} |')
L.append(f'| **합계** | **{len(schools)}** |')
L.append('')
L.append('유형별: ' + ' · '.join(f'{k} {v}개' for k, v in kinds.most_common()) + '\n')

L.append('## 2. 어떻게 파싱했나\n')
L.append('- **학교 목록**: 학교알리미 `pneiss_a06_s0_schoollist_json` (서울 323교·경기 499교)에서 고등학교 전수 → 교육부 「전국 외국어고·국제고·자사고·자공고 현황(2026.3.1.)」 명단과 대조해 특목·자사고를 확정하고, 강남·서초·송파·구리 소재 학교는 학교알리미 `school_json`의 `HS_KND_SC_NM`이 **일반고등학교**인 경우만 남겼습니다(특성화고·예고·체고·국악고 등 9교 제외).')
L.append('- **학년별 학생 수**: 공시 `3-가-1 학교 현황`(2026년, `apiType` 기준 동일 항목)에서 학급수·학생수 표를 읽었습니다.')
L.append('- **편제 과목**: 공시 `2-가 학교교육과정 편성·운영 및 평가에 관한 사항` 첨부파일을 내려받아, **2025학년도 입학생(2028 대입 대상)** 구간의 편제표에서 과목명을 추출했습니다. PDF는 PyMuPDF, HWP는 OLE 스트림 직접 해석, HWPX/XLSX/ZIP은 각 포맷 파서를 사용했습니다.')
L.append('- **과목명 정제**: 2개 이상 학교에서 등장했거나 표준 과목명 목록에 있는 이름만 남겨, 문장 조각이 과목으로 잡히는 오탐을 줄였습니다.')
L.append('- **대학**: 대교협 「2028학년도 모집단위별 반영과목 및 대학별 권장과목 자료집」 PDF(127쪽)의 PART 02를, 90도 회전된 표의 행·열 좌표를 이용해 파싱했습니다.')
L.append('')
L.append(f'첨부파일 형식 분포: ' + ' · '.join(f'{k} {v}' for k, v in fmt.most_common()) + '\n')
L.append(f'기준 학년 인식: 2025학년도 입학생 {cohort.get("2025",0)}교 · 2026학년도 입학생으로 대체 {cohort.get("2026",0)}교 · 연도 표제 미확인 {cohort.get("None",0)}교\n')

L.append('## 3. 직접 확인이 필요한 학교 (`needs_manual`)\n')
L.append('| 학교 | 지역 | 사유 | 공시 첨부파일 |')
L.append('|---|---|---|---|')
for s in sorted(needs, key=lambda x: x['name']):
    f = s.get('sourceFile') or ((s.get('sourceFiles') or [{}])[0].get('title', '') if s.get('sourceFiles') else '')
    L.append(f'| {s["name"]} | {s["area"]} {s["district"]} | {s.get("reason","").replace("|","/")} | {f.replace("|","/")} |')
L.append('')
L.append('→ 이 학교들은 사이트에서 **‘직접 확인 필요’** 배지로 표시되고, PDF를 끌어다 놓으면 브라우저에서 바로 매칭해 볼 수 있습니다. 스캔 이미지 PDF는 OCR이 필요합니다.\n')

L.append('## 4. 부분 확인 학교 (`partial`)\n')
L.append('| 학교 | 과목 수 | 사유 |')
L.append('|---|---|---|')
for s in sorted(partial, key=lambda x: x['name']):
    L.append(f'| {s["name"]} | {len(s["subjects"])} | {s.get("reason","").replace("|","/")} |')
L.append('')

L.append('## 5. 대학 DB\n')
L.append(f'- 파싱 완료: **{len(parsed_unis)}개 대학 / {sum(len(u["units"]) for u in parsed_unis)}개 모집단위** (협성대학교는 표가 있으나 권장과목 기재가 없어 0건)')
L.append('- 권장과목 미지정(자료집 기준): ' + ', '.join(uni_meta['unspecified']))
L.append('- 자료집 표지 목록에는 있으나 상세 표가 없어 파싱하지 못한 대학: ' + ', '.join(uni_meta['notParsed']))
L.append('- 학생부종합전형 미실시로 자료집에서 제외된 대학: ' + ', '.join(uni_meta['excluded']))
L.append('')
L.append('### 대학별 모집단위 수\n')
L.append('| 대학 | 지역 | 모집단위 | 자료집 페이지 |')
L.append('|---|---|---|---|')
for u in unis['universities']:
    if not u['units']:
        L.append(f'| {u["name"]} | {u["city"]} | 0 (자료 없음) | – |')
    else:
        L.append(f'| {u["name"]} | {u["city"]} | {len(u["units"])} | p.{u["page"]} |')
L.append('')

L.append('## 6. 알려진 한계 (사용자가 보고 고칠 수 있도록)\n')
L.append('1. **병합 셀** — 자료집 표는 모집단위·핵심·권장 셀이 세로로 병합되어 있습니다. 병합 경계를 넘는 행에서 핵심/권장 열의 대응이 원문과 어긋날 수 있어, 화면에 자료집 페이지 번호를 함께 표시합니다.')
L.append('2. **편성 ≠ 개설** — 편제표에 있어도 수강 인원·교사 확보에 따라 폐강될 수 있습니다. 이 도구는 편제표 사실만 보여 줍니다.')
L.append('3. **학년·학기 귀속** — PDF 표 구조가 학교마다 달라, 과목명은 확인했지만 학년·학기 배치를 확정하지 못한 학교가 있습니다(`partial`).')
L.append('4. **2025학년도 입학생 자료가 없는 학교** — 2026학년도 입학생 편제표로 대체했고, 그 사실을 화면에 표시합니다.')
L.append('5. **스캔 PDF** — 텍스트 층이 없어 자동 인식이 불가합니다(OCR 미적용).')
L.append('6. **HWPX/HWP** — 서식·표 병합에 따라 과목명만 잡히거나 일부 누락될 수 있습니다.')
L.append('7. **내신** — 5등급제 1등급 예상 인원은 학년 정원의 10% **상한 추정**이며, 과목별 실제 이수 인원과 다릅니다.')
L.append('')
L.append('## 7. 재현 방법\n')
L.append('```bash')
L.append('python3 scripts/01_schools.py            # 학교 목록 수집 + 범위 선별')
L.append('python3 scripts/01b_verify_general.py    # 일반고 여부 확인(학교종류 API)')
L.append('python3 scripts/02b_harvest_files.py     # 공시 2-가/3-가 첨부 수집')
L.append('python3 scripts/03_parse_schools.py      # 편제표 파싱')
L.append('python3 scripts/04b_universities.py scratch/kj2028.pdf out/universities_raw.json')
L.append('python3 scripts/05_build_data.py         # data/*.json 생성')
L.append('```')
L.append('')
L.append('※ 원본 공시 첨부파일(PDF/HWP)은 저작권·용량 문제로 저장소에 포함하지 않았습니다. 위 스크립트로 학교알리미에서 다시 받을 수 있습니다.')

path = os.path.join(REPO, 'PARSE_REPORT.md')
open(path, 'w').write('\n'.join(L) + '\n')
print('written', path, len('\n'.join(L)))
print(st, fmt, cohort)
