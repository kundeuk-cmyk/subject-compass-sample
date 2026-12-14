# `partial` 학교 품질 감사 보고서 (개발용 50교 vs 독립 검증용 50교)

> **생성일**: 2026-12-14 · **원칙**: `partial`→`verified` 임의 상향 0건, 미확인 과목은 `data_unavailable` 유지.

## 1. 전국 1,811교 현황 요약
- 전체 학교: **1811교** (`verified`: 1292, `partial`: 443, `needs_manual`: 76)
- `coverageScope.completeness` 분포: `full` 1176교 · `partial` 564교 · `none` 71교
- `groupExtractionStatus` 분포: `extracted` 856교 · `none_in_source` 609교 · `not_extracted` 346교
- 전체 과목 레코드 마스터 매핑률: 115,635 / 126,261 (91.6%)

## 2. 표본 분리 비교 (`dev_sample_ids` 50교 vs `qa_holdout_ids` 50교)
| 지표 | 개발 표본 (50교) | 독립 검증 표본 (50교) |
|---|---|---|
| 평균 추출 과목 수 | 80.9개 | 68.2개 |
| 3개 학년 모두 포함 | 37교 | 33교 |
| 입학생 연도 확정 | 34교 | 28교 |
| 선택군 추출 상태 | `{'extracted': 28, 'not_extracted': 22}` | `{'not_extracted': 31, 'extracted': 19}` |

## 3. 주요 `partial` 사유 분포 (독립 검증 표본 50교 기준)
- 2026학년도 입학생 편제표로 대체(2025학년도 입학생 편제표 미공시): 23교
- 편제표는 찾았으나 입학생 연도 표제를 확인하지 못함: 11교
- 입학생 연도 구분 표제 미확인 — 문서 전체에서 과목명만 추출: 5교
- 스캔 이미지 PDF — OCR로 과목명만 확인(학기 열 구조 미인식): 3교
- 2028 대입 대상(2025학년도 입학생) 편제표 미공시 — 2026학년도 입학생 편제표로 대체: 2교

## 4. 보완 원칙 확인
- 3개 학년 또는 입학생 연도가 확인되지 않은 `partial` 교 및 일부 학년만 확인된 `verified` 23교(`completeness="partial"`)에서는 미발견 과목을 `not_offered_confirmed`로 단정하지 않고 `data_unavailable`로 처리한다.
- 개발 표본 ID와 독립 검증 표본 ID의 교집합은 0건이다(`build/qa/sample_split.json`).
