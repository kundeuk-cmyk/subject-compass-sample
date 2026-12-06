# DATA_SCHEMA_V2.md — 6대 독립 사실 상태 및 원문 추적(Provenance) 데이터 계약 (`W0-03`)

> **버전**: 2.0.0 · **기준일**: 2026-12-06

## 1. 6대 독립 사실 상태 모델 (상태 혼용 원천 금지)

모든 고교-과목·전공 분석 레코드는 다음 6개 차원을 독립 필드로 저장·전달한다.

| # | 차원 | 필드 | 허용 값 / 구조 | 핵심 규칙 |
|---|---|---|---|---|
| **1** | 편성 확인 | `offeringStatus` | `'offered_confirmed'` | 공시 편제표에서 공식 `serviceSubjectId` 확인됨 (`편성 ≠ 실개설` 고지 필수) |
| **2** | 미편성 확인 | `offeringStatus` | `'not_offered_confirmed'` | `coverageScope.completeness === 'full'` 이고 해당 연도·학년·교과군 원문이 확인된 상태에서 미발견됨 |
| **3** | 데이터 확인 불가 | `offeringStatus` | `'data_unavailable'` | `needs_manual` / `partial` 학교 또는 `coverageScope` 확인 범위 밖 / 미공시 연도. **미편성으로 절대 단정 금지** |
| **4** | 실제 수업 확인 | `actualClassStatus` | `'verified_opened' \| 'unverified'` | NEIS `hisTimetable` 교차 확인 결과. `unverified`는 폐강/미편성이 아님 |
| **5** | 수강 제약 | `constraints` | `{ terms[], grades[], credits, creditConfirmed, groupId, pickLimit, groupExtractionStatus, prerequisites[] }` | `groupExtractionStatus`: `'none_in_source' \| 'extracted' \| 'not_extracted'`. 미확인 `pickLimit`/`credits`는 `null` 유지 |
| **6** | 외부 이수 경로 | `externalPaths[]` | `[{ institutionId, kind, region, applyWindow, url, linkStatus, gradingRuleId }]` | 공동교육과정·온라인학교(`'ㆍ'`), 학교 밖 교육(일괄 `'ㆍ'`) 성적 규칙 ID 연계 |

## 2. 확인 범위 (`coverageScope`) 계약

```json
{
  "cohortConfirmed": true,
  "coveredGrades": [1, 2, 3],
  "coveredGroups": ["국어", "수학", "영어", "사회", "과학"],
  "completeness": "full"
}
```
- `completeness`가 `'full'`이 아니고(`'partial'` 또는 `'none'`), 혹은 대상 과목의 교과군/학년이 `coveredGroups`/`coveredGrades`에 포함되지 않을 때 해당 과목 미발견 판정은 반드시 `'data_unavailable'`이어야 한다.

## 3. 제약조건 분석 5상태 (`feasibilityStatus`)

| 상태 코드 | 의미 |
|---|---|
| `feasible` | 필수·권장·OR·선수·택N·학점 제약을 모두 만족하는 학기 배정 경로 존재 |
| `conditionally_feasible` | 필수 요건은 충족 가능하나 권장 조건·권장 선수 또는 OR 분기 선택에 따라 조건부 충족 |
| `infeasible` | 추출된 제약(`extracted` 택N/선수/학점) 간 수학적 충돌로 동시 이수 불가 (`conflicts[]` 필수 첨부) |
| `indeterminate` | `groupExtractionStatus === 'not_extracted'` 또는 학기/학점 제약 미확인으로 확정 불가 |
| `search_incomplete` | 탐색 시간·노드 예산 초과로 미완료 (**절대 `infeasible`로 반환 금지**) |

## 4. 원문 추적(`provenance`) 필수 계약

모든 고교·대학·정책·보완 분석 결과는 다음 추적 메타를 포함한다.
- `schoolCurriculumVersion`: `{ cohortYear, sourceFile, sourceUrl, extractionMethod, dataStatus, coverageScope }`
- `universityAdmissionVersion`: `{ admissionYear, isPriorYearReference, sourceTitle, sourceUrl, sourcePage, rawRowRef }`
- `policyVersion`: `{ policyVersion, appliedPolicies: [{ policyId, version, document, clause, pageOrSection, url, verifiedAt }] }`
- `sources[]`: 원문 문서·조항·페이지/행·URL·확인일 배열.
