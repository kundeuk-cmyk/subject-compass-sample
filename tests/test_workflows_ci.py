#!/usr/bin/env python3
"""W5-01: CI · Data Health GitHub Actions 워크플로우 실제 구문·경로·실패 이슈 시뮬레이션 검증."""
import json
import os
import re
import subprocess
import sys

import yaml

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
CI_YML = os.path.join(BASE, '.github', 'workflows', 'ci-verify.yml')
DH_YML = os.path.join(BASE, '.github', 'workflows', 'data-health.yml')


def main():
    assert os.path.exists(CI_YML), 'missing ci-verify.yml'
    assert os.path.exists(DH_YML), 'missing data-health.yml'

    ci = yaml.safe_load(open(CI_YML, encoding='utf-8'))
    dh = yaml.safe_load(open(DH_YML, encoding='utf-8'))
    for path in (CI_YML, DH_YML):
        raw_wf = open(path, encoding='utf-8').read()
        for expr in re.findall(r'\$\{\{([^}]+)\}\}', raw_wf):
            assert '"' not in expr, f'GitHub Actions expression forbids double quotes in {os.path.basename(path)}: {expr}'

    # 1. Verify ci-verify runs tests/run_all.py cleanly
    ci_runs = '\n'.join(step.get('run', '') for step in ci['jobs']['verify']['steps'])
    assert 'python tests/run_all.py' in ci_runs, 'ci-verify missing run_all.py'

    # 2. Verify every referenced Python script in data-health exists, no year hardcoding, weekly rotation enabled
    raw_dh = open(DH_YML, encoding='utf-8').read()
    assert '2026' not in raw_dh, 'data-health.yml must not hardcode year 2026'
    dh_steps = dh['jobs']['health-check']['steps']
    check_step = next(s for s in dh_steps if s.get('id') == 'check')
    dh_runs = check_step['run']
    assert '--apply' not in dh_runs, 'data-health must remain dry-run only (no --apply)'
    assert '--rotate-weekly' in dh_runs and '--probe-next-year' in dh_runs, 'data-health missing weekly rotation or next-year probe'
    assert 'git push' not in dh_runs and 'git push' not in ci_runs, 'auto push forbidden'

    py_cmds = []
    for line in dh_runs.splitlines():
        line = line.strip()
        if line.startswith('python '):
            parts = line.split()
            script_rel = parts[1]
            assert os.path.exists(os.path.join(BASE, script_rel)), f'missing script in data-health: {script_rel}'
            py_cmds.append(parts)

    # 3. Actually execute offline deterministic check scripts from data-health locally
    offline_cmds = [c for c in py_cmds if '35_verify_remediation_links.py' not in c[1]]
    for cmd in offline_cmds:
        run_args = list(cmd[1:])
        if '27_refresh.py' in cmd[1]:
            run_args += ['--offline-preflight']
        res = subprocess.run([sys.executable] + run_args, cwd=BASE, capture_output=True, text=True, encoding='utf-8')
        assert res.returncode == 0, f'data-health step failed ({cmd}): {res.stderr or res.stdout}'

    # 4. Simulate drift/failure issue creation & deduplication payload
    issue_step = next(s for s in dh_steps if 'actions/github-script' in str(s.get('uses', '')))
    cond_if = str(issue_step.get('if', ''))
    assert "steps.check.outcome == 'failure'" in cond_if and "steps.check.outputs.changes_detected == 'true'" in cond_if
    js_body = issue_step['with']['script']
    assert 'listForRepo' in js_body and 'createComment' in js_body, 'issue deduplication missing'
    title_m = re.search(r"issueTitle\s*=\s*'([^']+)'", js_body)
    assert title_m, 'issueTitle missing'
    assert '--apply' in js_body and '승인' in js_body

    sim_payload = {
        'triggeredBy': cond_if,
        'issueTitle': title_m.group(1),
        'deduplicatesVia': 'listForRepo+createComment',
        'autoApplied': False,
    }
    os.makedirs(os.path.join(BASE, 'build', 'qa'), exist_ok=True)
    with open(os.path.join(BASE, 'build', 'qa', 'workflow_ci_sim.json'), 'w', encoding='utf-8') as f:
        json.dump(sim_payload, f, ensure_ascii=False, indent=2)

    print(f'OK — test_workflows_ci passed (ci-verify + data-health {len(offline_cmds)} offline dry-run scripts + issue payload sim)')


if __name__ == '__main__':
    main()
