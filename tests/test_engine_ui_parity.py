#!/usr/bin/env python3
"""Stage 3: Playwright UI/Report parity verification against ConstraintEngine."""
import functools
import glob
import http.server
import json
import os
import re
import socketserver
import subprocess
import sys
import threading

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))


def start_server():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=BASE)

    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=BASE, **kwargs)

        def log_message(self, format, *args):
            pass

    httpd = socketserver.TCPServer(('127.0.0.1', 0), QuietHandler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


def find_parity_scenarios():
    """Find 3 real (schoolId, cohortYear, unitId, expectedStatus) scenarios via Node."""
    js = r"""
    const fs = require('fs');
    const path = require('path');
    const BASE = process.cwd();
    const PolicyEngine = require('./js/engines/policy-engine.js');
    const ConstraintEngine = require('./js/engines/constraint-engine.js');
    PolicyEngine.init(
      JSON.parse(fs.readFileSync('./data/policy/curriculum_rules.json','utf8')),
      JSON.parse(fs.readFileSync('./data/policy/grading_rules.json','utf8')),
      JSON.parse(fs.readFileSync('./data/policy/cohort_admission_map.json','utf8'))
    );
    ConstraintEngine.init({ subjectsMaster: JSON.parse(fs.readFileSync('./data/subjects_master.json','utf8')), policyEngine: PolicyEngine });
    const unisDoc = JSON.parse(fs.readFileSync('./data/universities.json','utf8'));
    const cath = unisDoc.universities.find(u => u.name === '가톨릭대학교');
    const med = cath.units.find(un => /의예/.test(un.unit));
    const unitToken = cath.id + '::' + med.unit;
    const reqs = { required: med.coreSubjects || [], recommended: med.recSubjects || [] };
    const idx = JSON.parse(fs.readFileSync('./data/schools_index.json','utf8'));
    const out = {};
    for (const slug of Object.values(idx.meta.areaSlug)) {
      const doc = JSON.parse(fs.readFileSync(path.join(BASE, 'data/schools', slug + '.json'), 'utf8'));
      for (const sc of doc.schools) {
        sc._vdict = doc.vdict;
        const cy = sc.cohortYear || '2025';
        const f = ConstraintEngine.analyzeFeasibility(sc, reqs, { cohortYear: cy });
        if (!out[f.feasibilityStatus]) {
          out[f.feasibilityStatus] = { schoolId: sc.id, schoolName: sc.name, cohortYear: cy, unitToken, expectedStatus: f.feasibilityStatus };
        }
        if (out.feasible && out.infeasible && out.conditionally_feasible) break;
      }
      if (out.feasible && out.infeasible && out.conditionally_feasible) break;
    }
    console.log(JSON.stringify([out.feasible, out.infeasible, out.conditionally_feasible]));
    """
    proc = subprocess.run(['node', '-e', js], cwd=BASE, capture_output=True, text=True, encoding='utf-8', check=True)
    return json.loads(proc.stdout.strip())


def badge_label_text(badge_html):
    return re.sub(r'<[^>]+>', '', badge_html or '').strip()


def main():
    scenarios = find_parity_scenarios()
    assert len(scenarios) == 3 and all(scenarios), f'Missing scenario: {scenarios}'
    httpd, port = start_server()
    base_url = f'http://127.0.0.1:{port}'
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={'width': 1280, 'height': 900})
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(f'pageerror: {e}'))
            page.on('console', lambda m: errors.append(f'console.{m.type}: {m.text}') if m.type == 'error' else None)

            for sc in scenarios:
                sid = sc['schoolId']
                cy = sc['cohortYear']
                utok = sc['unitToken']
                planner_url = f"{base_url}/planner.html?s={sid}&c={cy}&u={utok}&tab=feasibility"
                page.goto(planner_url, wait_until='networkidle')
                page.wait_for_function(
                    "() => document.querySelector('#ptab-feasibility .card-header') && /\\d+과목/.test(document.querySelector('#ptab-feasibility').textContent)",
                    timeout=15000,
                )
                parity = page.evaluate("""async ([sid, cy, utok]) => {
                    const sc = await window.DataLoader.loadSchoolById(sid);
                    const unisDoc = await window.DataLoader.loadUniversities();
                    const targets = window.UrlCodec.resolveTargetsFromTokens([utok], unisDoc);
                    const t = targets[0];
                    const uniObj = unisDoc.universities.find(x => x.id === t.uniId);
                    const unitObj = uniObj.units.find(x => x.unit === t.unitName || x.unitId === t.unitId);
                    const res = window.ConstraintEngine.analyzeFeasibility(
                        sc,
                        { required: unitObj.coreSubjects || [], recommended: unitObj.recSubjects || [] },
                        { cohortYear: cy }
                    );
                    const badgeHtml = window.Shell.feasibilityBadge(res.feasibilityStatus);
                    const domEl = document.getElementById('ptab-feasibility');
                    return {
                        expectedStatus: res.feasibilityStatus,
                        badgeHtml: badgeHtml,
                        conflictsLen: res.conflicts.length,
                        warningsLen: res.warnings.length,
                        indetLen: res.indeterminateReasons.length,
                        nodesExplored: res.nodesExplored,
                        domText: domEl ? domEl.textContent : '',
                        domBadgeOuter: domEl && domEl.querySelector('.badge') ? domEl.querySelector('.badge').outerHTML : '',
                        schoolLabel: (document.getElementById('plSchoolActiveLabel') || {}).textContent || ''
                    };
                }""", [sid, cy, utok])

                assert parity['expectedStatus'] == sc['expectedStatus'], f"Status mismatch: {parity['expectedStatus']} != {sc['expectedStatus']}"
                ui_label = badge_label_text(parity['domBadgeOuter'])
                eng_label = badge_label_text(parity['badgeHtml'])
                assert ui_label == eng_label, f"{sc['schoolName']} planner badge mismatch: UI={ui_label!r} vs Engine={eng_label!r}"
                assert sc['schoolName'] in parity['schoolLabel'], f"School name {sc['schoolName']} missing in active label: {parity['schoolLabel']}"
                if parity['conflictsLen'] > 0:
                    assert f"충돌 지점 ({parity['conflictsLen']}건)" in parity['domText'], f"Conflict count mismatch on {sc['schoolName']}"
                if parity['indetLen'] > 0:
                    assert f"확인 불가 사유 ({parity['indetLen']}건" in parity['domText'], f"Indeterminate count mismatch on {sc['schoolName']}"
                if parity['warningsLen'] > 0:
                    assert f"유의·권장 선수 확인 ({parity['warningsLen']}건)" in parity['domText'], f"Warning count mismatch on {sc['schoolName']}"

                # Verify consultation report page parity (uses active Store scenario just saved by planner)
                page.goto(f"{base_url}/my-plan.html", wait_until='networkidle')
                page.wait_for_function(
                    f"() => (document.getElementById('reportStudioBody') || {{}}).textContent.includes({json.dumps(sc['schoolName'])})",
                    timeout=15000,
                )
                rep_check = page.evaluate("""() => {
                    const body = document.getElementById('reportStudioBody');
                    return {
                        text: body ? body.textContent : '',
                        html: body ? body.innerHTML : ''
                    };
                }""")
                assert eng_label in rep_check['text'], f"{sc['schoolName']} report missing status label {eng_label}"
                assert sc['schoolName'] in rep_check['text'], f"{sc['schoolName']} missing in consultation report"
                assert '출처' in rep_check['text'] or '원문' in rep_check['text'], f"{sc['schoolName']} report missing provenance marker"

            assert not errors, f'Browser errors detected: {errors}'
            browser.close()
    finally:
        httpd.shutdown()

    print('OK — test_engine_ui_parity passed (3 scenarios x planner + my-plan report parity, 0 console/page errors)')


if __name__ == '__main__':
    main()
