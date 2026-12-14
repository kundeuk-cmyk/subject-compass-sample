# 과목나침반 V2 · 고교·대학 교육과정 설계 플랫폼 (전국 1,811개교)

전국 고등학교의 **교육과정 편제표(선택과목 개설 현황)**와 **2028학년도 대입(2022 개정 교육과정) 대학별 핵심·권장과목**을 원문 근거와 함께 대조해, 고교 선택과 대학 진학 설계를 돕는 **서버 없는 정적 웹 플랫폼(7페이지·6대 분석 엔진)**입니다.

- **서비스 (V2.0 Beta)**: https://kundeuk-cmyk.github.io/subject-compass-sample/ (데이터 기준일: `2026-12-14` · GitHub Pages 공개 정적 자산 전용 `gh-pages` 브랜치 배포)
- **절대 원칙**: 합격 가능성 예측, 내신 유불리 점수화, 학교 서열화 및 판단 어휘를 사용하지 않으며, 검증된 공시·입학처·교육정책 원문에 근거한 사실과 제약·보완 경로만 제공합니다. Beta 버전의 자동 추출 특성상 일부 과목·학점·선택군이 누락되거나 `확인 불가`로 표시될 수 있으므로 최종 결정 전 학교·입학처 원문을 직접 확인해야 합니다.

## 문서 안내

| 문서 | 내용 |
|---|---|
| [INTEGRATED_IMPROVEMENT_PLAN_V2.md](INTEGRATED_IMPROVEMENT_PLAN_V2.md) | V2 통합 개선계획서 (Phase 0~6, 40개 작업 ID) |
| [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) | 40개 작업 ID별 구현·검증 상태 추적표 |
| [TEST_EVIDENCE.md](TEST_EVIDENCE.md) | 기준선 재현 및 단계별 실측 검증 증적 |
| [DECISION_LOG.md](DECISION_LOG.md) | 정책 원문 해석·아키텍처·테스트 정정 의사결정 기록 |
| [PARSE_REPORT.md](PARSE_REPORT.md) | 수집·파싱 결과 보고서(정직성 기록) |
| [UNRESOLVED_ITEMS.md](UNRESOLVED_ITEMS.md) | 미완 항목 통합 기록 및 남은 한계 |
| [docs/LOCAL_INSPECTION_GUIDE.md](docs/LOCAL_INSPECTION_GUIDE.md) | 로컬 미리보기 · 18장 검수 스크린샷 · A4 PDF 안내 |
| [DESIGN.md](DESIGN.md) · [CHANGELOG.md](CHANGELOG.md) | 초기 설계서 및 V2 변경 이력 |

---

## 수집 범위 (전국 1,811개교 · 16개 조회 지역)

| 지역(시·도) | 학교 수 | `verified` | `partial` | `needs_manual` | 자동 인식률 |
|---|---:|---:|---:|---:|---:|
| 서울 | 240 | 192 | 43 | 5 | 97.9% |
| 부산 | 101 | 82 | 19 | 0 | 100.0% |
| 대구 | 73 | 54 | 19 | 0 | 100.0% |
| 인천 | 96 | 69 | 22 | 5 | 94.8% |
| 전남광주 | 131 | 87 | 32 | 12 | 90.8% |
| 대전 | 49 | 38 | 11 | 0 | 100.0% |
| 울산 | 47 | 29 | 15 | 3 | 93.6% |
| 세종 | 19 | 13 | 5 | 1 | 94.7% |
| 경기 | 414 | 294 | 113 | 7 | 98.3% |
| 강원 | 91 | 60 | 24 | 7 | 92.3% |
| 충북 | 58 | 43 | 12 | 3 | 94.8% |
| 충남 | 81 | 59 | 19 | 3 | 96.3% |
| 전북 | 99 | 62 | 23 | 14 | 85.9% |
| 경북 | 132 | 76 | 48 | 8 | 93.9% |
| 경남 | 156 | 112 | 36 | 8 | 94.9% |
| 제주 | 24 | 22 | 2 | 0 | 100.0% |
| **합계** | **1,811** | **1,292 (71.3%)** | **443 (24.5%)** | **76 (4.20%)** | **95.80%** |

- 전국 17개 시·도를 **16개 조회 지역**으로 제공합니다(광주·전남은 2026년 행정통합으로 학교알리미가 `전남광주통합특별시` 한 지역으로 제공).
- 유형별: 일반고 1,644 · 자율고(자사고 89 · 자공고 13) 102 · 특목(외국어고 28 · 과학고 26 · 국제고 8 · 과학영재학교 3) 65. 특성화고·예술고·체육고·마이스터고·해사고는 제외했습니다.
- **자동 인식률 95.80%**(목표 ≥ 95% 달성) · **`needs_manual` 76교(4.20%)**(목표 ≤ 90교 / ≤ 5.0% 달성) · `coverageScope.completeness == 'full'` **1,176교**(`verified` 1,292교 중 `sourceCoverageEvidence` 미충족 116교 분리). 남은 76교 전수는 `reasonCode`(`NO_ATTACHMENT` 31 · `NARRATIVE_ONLY` 34 · `PARTIAL_TABLE` 6 · `LOW_SCAN_QUALITY` 5)와 원문·홈페이지 URL을 함께 제공합니다.
- **과목 레코드 126,261건** · 공식 마스터 매칭 115,635건(91.6%) · 확정 학점 `creditConfirmed` 105,072건(미확인은 `defaultCreditHint` 18,459건으로 분리) · 선택군 `pickLimit` 실추출 28,654건(`group` 35,141건 · `extracted` 856교, 미추출은 `null` 유지) · `subjects_master.json` **166종** · `subjects.json` 931건.
- **NEIS 시간표 실수집(`W2-06`, 기준일 2026-12-06)**: 학교코드 확정 매핑 **1,787/1,811교(98.67%)** · 복수후보 모호(`ambiguous_mapping`) **0교** · 미매핑 **24교**(`closed_school` 19 · `merged_or_consolidated` 3 · `code_or_kind_mismatch` 1 · `mapping_failed` 1) · 학급정보 **1,786교** · 2025·2026 시간표 확인 **1,785교(98.56%)** · **[엄격 일치] 입학년도·학기 일치 개설확인(`verified_opened`) 45,060/126,261건(35.69%)** · **[참고 이력] 타 연도·학기 관측 37,736건(29.94%, 개설확정 제외)** · 시간표 단독 추가 관측 141,339건(원본 편제표 미주입, 미관측 과목 미편성·폐강 단정 금지). 일반 사용자는 인증키 없이 정적 데이터를 조회하며, 본인 NEIS 키 입력 시 브라우저 CORS로 최신 시간표를 직접 조회할 수 있습니다.
- **대학**: 전국 4년제 **206개교 · 1,053개 모집단위** 수록(`serviceSubjectId` 연계 **99.85% = 3,953/3,959**, `specified` 45 + `specified_admission` 4 = 권장과목 확인 49교 · `unspecified` 149교 · `needs_manual` 0교 · `unverified` 8교). 미확인 82교 중 74교는 2026-12-14에 2028학년도 입학전형 시행계획 원문을 직접 확인해 `unspecified`로 반영했습니다.
- **기준 학년 및 정책 연계**: 2028학년도 대입 대상 = **2025학년도 입학생**(2022 개정 교육과정). 고교 입학년도뿐 아니라 실제 수강 학년도에 따른 소급 적용(2025 입학생의 2026 고2 선택과목 포함 출석률 2/3 이수 기준, 국·수·영 이수학점 상한 81학점 + 초과 50%, 수강자 5명 이하 제15조 제10항 선택 기재)은 `data/policy/*.json`에서 관리합니다.
- **6대 독립 사실 상태 & 비확인 구분**: `partial`·`needs_manual` 학교 및 `coverageScope` 확인 범위 밖 과목은 `not_offered_confirmed`로 단정하지 않고 `data_unavailable`로 유지하며, 모든 분석 결과에 원문 출처(`provenance`)를 함께 기록합니다.

## 데이터 구조 — 전국 분할 로딩 (V2)

| 파일 | 내용 | 크기 / 규모 |
|---|---|---:|
| `data/stats_summary.json` | 홈 첫 화면용 요약 통계(3G Fast TTI `665ms` · NEIS 기준일 포함) | 222B |
| `data/neis_summary.json` | 전국 1,811교 NEIS 매핑·학급·시간표 통계(인증키 없이 조회) | 16개 권역 |
| `data/schools_index.json` | 첫 화면용 경량 색인(영구 UUID·지역·상태·`cov`/`grpExt`·`shortId`) | 572.2KB (1,811교) |
| `data/match_index.json` | 전국 매칭·역방향용 압축 과목 색인(과목 id·학년 비트·택1 비트) | 1,292.1KB (1,811교) |
| `data/schools/{sido}.json` | 시도별 상세(과목·`coverageScope`·`groupExtractionStatus`·`provenance`·`versions`·`neis`) | 16개 파일 (126,261건) |
| `data/subjects_master.json` | 2015↔2022 공식 마스터 및 Crosswalk(`partial_overlap` `autoSatisfied: false`) | 166종 |
| `data/universities.json` · `major_roadmaps.json` | 206교·1,053개 모집단위(원문 `provenance`) 및 8대 계열 동적 로드맵 | 206교 · 8대 계열 |
| `data/policy/*.json` | 교육과정·성적·대입연계 원문 정책 규칙(UI 하드코딩 0건) | 3개 정책 파일 |
| `data/remediation.json` | 전국 16개 권역 공동교육과정·온라인학교·학교밖 교육 경로(HTTP 200 검증 41건) | 16개 권역 |

## V2 7페이지 아키텍처 & 6대 분석 엔진

- **7개 독립 기능 페이지**:
  1. `index.html` (`js/pages/home.js`): 진로·진학 상황별 진입, 초성 빠른 검색, 최근 조회 카드
  2. `schools.html` (`js/pages/schools.js`): 시·도 → 시군구 → 유형 3단 드릴다운, 고교 종합 프로파일, 입학년도별 편제 변화 Diff, 2~3교 병렬 비교, 로컬 PDF 편제표 파싱(5단계 진행 표시)
  3. `universities.html` (`js/pages/universities.js`): 전국 206교·1,053개 모집단위 검색, 8대 계열 로드맵, 대입년도 비교, 대학·학과 → 고교 역방향 탐색(기본 정렬 `region_name`: 시·도 → 시군구 → 학교명 가나다순, 확인 수 정렬은 사용자 선택 시에만 제공)
  4. `planner.html` (`js/pages/planner.js`): 제약조건 5분류(`feasible` / `infeasible` / `conditionally_feasible` / `indeterminate` / `search_incomplete`) 기반 동시 수강 가능성 분석, 6학기 192학점·국수영 상한 체크보드, 미개설 보완 경로·성적 처리 규칙(`'ㆍ'`) 연계
  5. `grades.html` (`js/pages/grades.js`): 내신 5등급제/9등급제 독립 시뮬레이션, 학년 정원·수강 인원 모수, `n<=5` 제15조 제10항 선택 기재 안내
  6. `my-plan.html` (`js/pages/my-plan.js`): 최대 10개 시나리오 관리·이름 변경, 오프라인 비LLM 상담 보고서 자동 생성·섹션 토글·A4 인쇄, 단축 URL/Web Share 복사, 세션 API 키·전체 초기화(`dialog`)
  7. `guide.html` (`js/pages/guide.js`): `data/policy/*.json` 동적 정책 해설, 16권역 외부 이수 현황, 오류 제보·데이터 변경 이력(`data/changelog.json`), 30초 퀵 가이드(`<dialog>`)
- **6대 독립 엔진 (`js/engines/*.js`)**: `policy-engine.js`, `match-engine.js`, `constraint-engine.js`, `grade-engine.js`, `remediation-engine.js`, `report-engine.js`
- **코어·서비스 (`js/core/*.js`, `js/services/*.js`)**: `store.js`, `data-loader.js`, `url-codec.js` (`shortId` 단축 URL 및 기존 UUID `?s=<uuid>&u=...` 무손실 호환), `shell.js` (공통 네비게이션·Impeccable 라이트 토큰), `pdf-upload.js`, `ai-briefing.js`

## 개인정보·저장 경계

- 로그인·회원가입과 자체 백엔드 서버가 없습니다.
- **API 키(`dataKey`, `llmKey`) 및 로컬 PDF 파싱 결과(`pdf:...`)**는 브라우저 **`sessionStorage`**에만 보관하며 설정 JSON 내보내기 파일에 포함하지 않습니다. PDF 파싱 결과를 `sessionStorage`에 유지해 7개 페이지 간 이동 시 유실되지 않으며 브라우저 종료 시 파기됩니다.
- **상담 메모·자유 텍스트·개인 시나리오**는 브라우저 **`localStorage`**에만 보관하며 공유 URL 및 외부 LLM 프롬프트에 절대 포함하지 않습니다.
- 선택적 AI 브리핑 실행 시 외부 LLM API에는 공개된 고교·대학 편제 사실과 사용자 선택 과목 컨텍스트만 전송됩니다.

## 실행 및 검증

```bash
# 보안 강화 로컬 미리보기 서버로 실행 (.env 및 비공개 디렉토리 HTTP 403 차단)
python scripts/safe_static_server.py --port 8000
# → http://127.0.0.1:8000/

# 1) 일반 CI 검증 (결정적 37스위트 · NEIS 실 외부 API 호출 제외 · GitHub Actions 표준)
python tests/run_all.py --mode ci

# 2) 로컬 전체 통합 검증 (37스위트 + .env 기반 NEIS 실 API 통합 포함)
python tests/run_all.py --mode full

# 3) 실 API 통합 검증만 실행 (.env NEIS_API_KEY 필수)
python tests/run_all.py --mode live-api

# 4) 의존성 설치 (CI 검증 vs 로컬 원문 OCR 감사 구분)
pip install -r requirements-ci.txt          # 일반 CI / 브라우저 / PDF 검증
npm ci                                    # axe-core 4.14.1 접근성 검증
# pip install -r requirements-local-audit.txt  # 로컬 원문 표·OCR 감사 시 추가 설치

# 5) 문서 수치·정적 HTML 금지 어휘 교차 검증
python scripts/verify_doc_sync.py
```

### 연간 갱신 배치 및 Windows 실행 스크립트 (유지보수 운영 체계)

```bash
# Windows 관리자용 배치 (더블클릭 루트 고정 pushd · UTF-8 CRLF · .env 자동 로드 · 승인 게이트)
check_data_updates.bat                  # 당해 연도 자동 인식 · 순환 40교 · 차년도 발표 확인 · 링크 41건 (data/ 무변경)
check_data_updates.bat AUTO ALL         # 당해 연도 전국 1,811교 전체 점검
refresh_data.bat AUTO ALL               # 일시별 백업 보존 · 전국 수집/사본 검증 · NEIS 연결확인 · staging_manifest.json 생성
refresh_data.bat 2027 24 서울           # 지정 연도·표본·지역별 격리 사본 갱신
publish_data.bat                        # staging_manifest.json 해시 검증 후 무재수집 운영 반영 · SHA-256 완전 롤백 · 별도 [Y/N] 승인 배포

# Python CLI 직접 실행
python scripts/27_refresh.py --bootstrap                                         # 당해 연도 기준 1,811교 매니페스트 생성
python scripts/27_refresh.py --dry-run --rotate --limit 40 --probe-next-year     # 체크포인트 순환 + 차년도 확인
python scripts/27_refresh.py --dry-run --rotate-weekly --limit 40 --probe-next-year  # CI 주간 슬롯 순환 (46주 100%)
python scripts/rehearse_refresh.py                                               # 격리 사본 누적·롤백 리허설
```

## 데이터 출처 및 유의사항

- **실제 공시·정책 원문**: 학교알리미 정보공시(`2-가 학교교육과정 편성·운영 및 평가에 관한 사항`, `3-가-1 학교 현황`), 대교협 「2028학년도 모집단위별 반영과목 및 대학별 권장과목 자료집」, 각 대학 입학처 2028 입학전형 시행계획·가이드북, 교육부 고시 제2022-33호·훈령 제15조·국가교육위원회 제64차(2026-01-15) 심의·의결 원문을 반영했습니다.
- **편성 ≠ 개설**: 학교 편제표에 편성되어 있어도 실제 수강 인원·교사 수급에 따라 미개설되거나 공동·온라인학교로 이수할 수 있습니다.
- **미추출/미확인 분리**: 학점이 확인되지 않은 과목은 확정 학점(`creditConfirmed`)으로 취급하지 않으며, 선택군 수(`pickLimit`)가 원문에서 확인되지 않은 과목은 임의 값으로 보간하지 않고 `null`로 유지합니다.
- 공시·공개 자료를 정리한 교육과정 설계 참고 도구이며, 입시 결과나 개인별 유불리를 판정하지 않습니다.
