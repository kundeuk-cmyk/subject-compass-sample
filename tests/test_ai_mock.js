'use strict';

const assert = require('assert');
const path = require('path');

const BASE = path.resolve(__dirname, '..');
const AiBriefing = require(path.join(BASE, 'js', 'services', 'ai-briefing.js'));

let passed = 0;
async function check(name, fn) { await fn(); passed++; }

const SAMPLE_FACTS = {
  school: { name: '중동고등학교', area: '서울', cohort: '2026', status: 'verified' },
  memo: 'SENSITIVE_LOCAL_MEMO_DO_NOT_SEND',
  memoText: 'COUNSELOR_PRIVATE_NOTE',
  freeText: 'STUDENT_PRIVATE_THOUGHT',
  apiKey: 'should_not_appear_in_prompt',
  subjectCatalog: ['물리학', '화학', '생명과학', '미적분Ⅱ', '고급수학Ⅱ', '양자역학입문'],
  targets: [{
    uniName: '서울대학교',
    unitName: '컴퓨터공학부',
    coreSummary: { total: 2, offeredConfirmed: 2 },
    recSummary: { total: 1, offeredConfirmed: 1 },
    core: ['미적분Ⅰ', '미적분Ⅱ'],
    rec: ['물리학']
  }]
};

function makeFetchMock(status, payload) {
  let calledUrl = '';
  let calledBody = '';
  const fn = async (url, init) => {
    calledUrl = url;
    calledBody = init && init.body ? String(init.body) : '';
    return {
      ok: status >= 200 && status < 300,
      status,
      json: async () => payload
    };
  };
  fn.getLastCall = () => ({ url: calledUrl, body: calledBody });
  return fn;
}

(async function run() {
  // 1. 동의 미체크 시 차단
  await check('01_rejects_without_consent', async () => {
    await assert.rejects(() => AiBriefing.requestBriefing({ consentGiven: false, provider: 'openai', apiKey: 'k', facts: SAMPLE_FACTS }), /동의/);
  });

  // 2. API 키 누락 시 차단
  await check('02_rejects_without_api_key', async () => {
    await assert.rejects(() => AiBriefing.requestBriefing({ consentGiven: true, provider: 'openai', apiKey: '', facts: SAMPLE_FACTS }), /API 키/);
  });

  // 3. 미지원 제공자 거부
  await check('03_rejects_unsupported_provider', async () => {
    await assert.rejects(() => AiBriefing.requestBriefing({ consentGiven: true, provider: 'none', apiKey: 'k', facts: SAMPLE_FACTS }), /지원되지 않는/);
  });

  // 4. sanitizeFacts / buildPrompt 메모·자유텍스트·키 비유출 검증
  await check('04_prompt_strips_all_memos_and_keys', async () => {
    const prompt = AiBriefing.buildPrompt(SAMPLE_FACTS);
    assert.strictEqual(prompt.includes('SENSITIVE_LOCAL_MEMO_DO_NOT_SEND'), false);
    assert.strictEqual(prompt.includes('COUNSELOR_PRIVATE_NOTE'), false);
    assert.strictEqual(prompt.includes('STUDENT_PRIVATE_THOUGHT'), false);
    assert.strictEqual(prompt.includes('should_not_appear_in_prompt'), false);
    assert.ok(prompt.includes('중동고등학교'));
  });

  // 5. OpenAI 정상 Mock 응답 검증 통과
  await check('05_openai_clean_mock_passes', async () => {
    const mock = makeFetchMock(200, {
      model: 'gpt-4o-mini',
      choices: [{ message: { content: '중동고등학교 편제 확인 결과 핵심과목 2/2, 권장과목 1/1이 확인됩니다.' } }]
    });
    const res = await AiBriefing.requestBriefing({ consentGiven: true, provider: 'openai', apiKey: 'mock-key', facts: SAMPLE_FACTS, fetchImpl: mock });
    assert.strictEqual(res.validation.ok, true);
    assert.strictEqual(mock.getLastCall().body.includes('SENSITIVE_LOCAL_MEMO'), false);
  });

  // 6. Gemini 정상 Mock 응답 검증 통과
  await check('06_gemini_clean_mock_passes', async () => {
    const mock = makeFetchMock(200, {
      candidates: [{ content: { parts: [{ text: '중동고등학교 기준 미적분Ⅰ, 미적분Ⅱ, 물리학이 편제표에 확인됩니다(2/2).' }] } }]
    });
    const res = await AiBriefing.requestBriefing({ consentGiven: true, provider: 'gemini', apiKey: 'mock-gm', facts: SAMPLE_FACTS, fetchImpl: mock });
    assert.strictEqual(res.validation.ok, true);
    assert.ok(mock.getLastCall().url.includes('generativelanguage.googleapis.com'));
  });

  // 7. 금지 어휘('유리', '추천', '합격 예측') 검출
  await check('07_detects_banned_terms', async () => {
    const mock = makeFetchMock(200, {
      choices: [{ message: { content: '중동고등학교는 서울대 진학에 매우 유리하고 합격 예측이 높으며 이 과목을 추천합니다.' } }]
    });
    const res = await AiBriefing.requestBriefing({ consentGiven: true, provider: 'openai', apiKey: 'mock', facts: SAMPLE_FACTS, fetchImpl: mock });
    assert.strictEqual(res.validation.ok, false);
    assert.ok(res.validation.banned.includes('유리'));
    assert.ok(res.validation.banned.includes('합격 예측'));
    assert.ok(res.validation.banned.includes('추천'));
  });

  // 8. 부정 문맥('추천하지 않습니다')은 허용되는지 확인
  await check('08_allows_negated_disclaimer', async () => {
    const v = AiBriefing.validateResponse('이 요약은 합격을 보장하지 않으며 특정 학교를 추천하지 않습니다.', SAMPLE_FACTS);
    assert.strictEqual(v.banned.length, 0);
  });

  // 9. FACTS에 없는 환각 과목명('고급수학Ⅱ', '양자역학입문') 검출
  await check('09_detects_hallucinated_subjects', async () => {
    const mock = makeFetchMock(200, {
      choices: [{ message: { content: '학생은 추가로 고급수학Ⅱ와 양자역학입문을 반드시 들어야 합니다.' } }]
    });
    const res = await AiBriefing.requestBriefing({ consentGiven: true, provider: 'openai', apiKey: 'mock', facts: SAMPLE_FACTS, fetchImpl: mock });
    assert.strictEqual(res.validation.ok, false);
    assert.ok(res.validation.unknownSubjects.includes('고급수학Ⅱ'));
    assert.ok(res.validation.unknownSubjects.includes('양자역학입문'));
  });

  // 10. N/M 수치 불일치('5/7') 검출
  await check('10_detects_number_ratio_mismatch', async () => {
    const v = AiBriefing.validateResponse('핵심과목 5/7이 확인됩니다.', SAMPLE_FACTS);
    assert.strictEqual(v.ok, false);
    assert.ok(v.numbers.includes('5/7'));
  });

  // 11. HTTP 429 한도 초과 오류 처리 (자동 유료 폴백 금지)
  await check('11_http_429_rejects_cleanly_without_fallback', async () => {
    const mock = makeFetchMock(429, { error: 'rate limited' });
    await assert.rejects(() => AiBriefing.requestBriefing({ consentGiven: true, provider: 'gemini', apiKey: 'mock', facts: SAMPLE_FACTS, fetchImpl: mock }), /429/);
  });

  // 12. 빈 응답 처리
  await check('12_empty_response_flagged_invalid', async () => {
    const mock = makeFetchMock(200, { choices: [{ message: { content: '' } }] });
    const res = await AiBriefing.requestBriefing({ consentGiven: true, provider: 'openai', apiKey: 'mock', facts: SAMPLE_FACTS, fetchImpl: mock });
    assert.strictEqual(res.validation.ok, false);
  });

  console.log(`OK — test_ai_mock passed (${passed} mock cases, 0 live API calls)`);
})();
