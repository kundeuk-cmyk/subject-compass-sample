# AGENTS.md — 과목나침반 V2 개발·검증 헌장

> **기준일**: 2026-12-06 · **적용 대상**: `c:\Users\user\Documents\subject-compass-sample-main`

## 1. 제품 목적 및 절대 금지 원칙
- 본 서비스는 **고교 선택과 대학 진학을 위한 근거 기반 교육과정 설계 플랫폼**이다.
- **절대 금지**: 합격 가능성 예측, 내신 유불리 점수화, 학교 서열화·추천 어휘 노출("추천/적합/우수/유리/불리/합격 예측/당락" 등 긍정 문맥 사용 0건).
- **적극 분석**: 검증된 공시·입학처·교육정책 원문에 근거한 교육과정 구조 차이, 동시 수강 가능성, 이수 조건, 제약·충돌 지점, 외부 이수 경로 및 성적 처리 규칙 분석.

## 2. 12대 착수 전 보완 준수사항
1. **정책 다차원 평가**: `PolicyEngine`은 고교 입학년도뿐 아니라 실제 수강 학년도, 학교 유형, 교과 유형, 정책 시행일·소급 적용(2025 입학생의 2026년 고2 선택과목에도 2026 이수 기준 개편 적용)을 반영한다. 정책 수치는 UI에 하드코딩하지 않고 `data/policy/`로 관리한다.
2. **비편성 판정 엄격화**: 학교 전체 `verified`/`partial`만으로 `not_offered_confirmed`를 결정하지 않는다. `coverageScope`(입학년도·학년·교과군별 원문 확인 범위와 완전성)를 확인해 부분 확인 자료 또는 확인 범위 밖 과목은 `data_unavailable`로 유지한다.
3. **Crosswalk 및 ID 구분**: 공식 교육부 과목 코드(`officialCode`, 미확인 시 `null`)와 서비스 생성 불변 식별자(`serviceSubjectId`)를 구분한다. 2015↔2022 `partial_overlap` / `split_to` / `merged_from`은 동일 과목 이수로 자동 인정하지 않는다(`autoSatisfied: false`).
4. **제약조건 5분류**: 필수·권장·OR·선수과목(필수/권장)·택N·학점 제약을 개별 처리하며, `feasible` | `infeasible` | `conditionally_feasible` | `indeterminate` | `search_incomplete` 5상태를 구분한다. 계산 시간/탐색 예산 초과는 `search_incomplete`로 반환하며 절대 `infeasible`로 처리하지 않는다.
5. **선택군 추출 상태 구분**: `groupExtractionStatus`로 `none_in_source`(원문에 선택군 없음) | `extracted`(추출 완료) | `not_extracted`(정보 미추출)를 구분한다.
6. **데이터 품질 무결성**: 지표 달성을 위해 `partial`을 임의 `verified`로 상향하거나 유효 과목을 제거하지 않는다. 파서 개선용 표본과 최종 독립 검증 표본을 분리한다.
7. **역방향 고교 검색 기본 정렬**: 기본 정렬은 **지역(시·도 → 시군구) · 학교명 가나다순**(`region_name`)이며, 확인 수(`coverage`) 정렬은 사용자 명시 선택 시에만 제공한다. 학교 순위 번호(#1, #2) 및 추천 점수를 제공하지 않는다.
8. **영구 식별자 및 무손실 URL**: 학교 UUID `id`와 모집단위 식별자를 영구 유지하며, URL 길이 단축보다 기존 링크 호환성(`?s=<uuid>&u=...`)과 선택 정보의 무손실 복원을 우선한다.
9. **API 키 세션 저장 & 메모 비유출**: API 키(`dataKey`, `llmKey`)는 기본 `sessionStorage`에 저장하며 설정 내보내기 파일에 포함하지 않는다. 상담 메모와 자유 텍스트는 공유 URL 및 외부 LLM 프롬프트에 절대 포함하지 않는다.
10. **PDF 업로드 7페이지 유지**: 로컬 PDF 파싱 결과(`pdf:...`)는 `sessionStorage`에 보관해 7개 기능 페이지 간 이동 시 유실되지 않게 한다.
11. **원문 추적성(Provenance)**: 모든 분석 결과에 학교 편제 버전, 대학 대입자료 버전, 정책 버전, 원문 출처(문서명·조항·페이지/행·URL·확인일)를 기록한다.
12. **100% 실데이터 연산**: 모든 기능과 통계는 `data/*.json`에서 동적으로 계산하며 특정 학교·학과용 하드코딩을 금지한다.

## 3. 승인 경계 (사전 승인 없이 금지)
- 유료 API·유료 서비스 호출 금지(테스트는 Mock 픽스처만 사용).
- 운영 배포(`git push` / 라이브 덮어쓰기) 및 운영 데이터 반영(`--apply`) 금지.
- 기존 원본 데이터의 비가역적 삭제 금지(기존 `integrated_improvement_plan.md` 및 원본 파일 보존).
- 외부 사용자 대상 시범운영 및 개인정보 수집 금지(AI 로컬 E2E 검증을 실사용자 시범운영으로 기록하지 않음).
- 승인된 프로젝트 폴더(`c:\Users\user\Documents\subject-compass-sample-main`) 외부 접근·수정 금지.

## 4. NEIS API 및 환경변수 규칙
- 무료 NEIS OpenAPI 시간표 검증은 `os.environ.get("NEIS_API_KEY")`를 통해서만 사용한다.
- 소스코드·저장소·로그·설정 내보내기에 인증키를 절대 기록하지 않는다.
- `NEIS_API_KEY` 미제공 시 실수집만 `BLOCKED`로 관리하고, 픽스처 기반 모듈·테스트·나머지 기능 구현은 중단 없이 계속한다.

## 5. 상태 관리 및 완료 기준
- 작업 상태는 `NOT_STARTED` / `IN_PROGRESS` / `IMPLEMENTED` / `VERIFIED` / `BLOCKED` 5단계로 구분하며 `IMPLEMENTATION_STATUS.md`에 실시간 기록한다.
- `IMPLEMENTED`와 `VERIFIED`는 엄격히 구분한다. 파일·함수 존재, 단순 화면 렌더만으로 `VERIFIED` 처리하지 않고 수용 테스트·실데이터·E2E 검증 증적을 `TEST_EVIDENCE.md`에 기록한 뒤에만 `VERIFIED`로 전환한다.
- 기존 테스트 기대값 수정 시 근거를 `DECISION_LOG.md`에 기록하며 테스트를 삭제·스킵해 통과시키지 않는다.
