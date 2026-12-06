#!/usr/bin/env python3
"""공용 분할 데이터 로더 — 구버전 data/schools.json 참조를 대체한다 (TEST-01)."""
import json
import os

BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DATA = os.path.join(BASE, 'data')


def load_schools_index():
    with open(os.path.join(DATA, 'schools_index.json'), encoding='utf-8') as f:
        return json.load(f)


def load_all_schools():
    idx = load_schools_index()
    out = []
    for area, slug in idx['meta']['areaSlug'].items():
        with open(os.path.join(DATA, 'schools', f'{slug}.json'), encoding='utf-8') as f:
            doc = json.load(f)
            out.extend(doc.get('schools') or [])
    return out, idx['meta']


def load_universities():
    with open(os.path.join(DATA, 'universities.json'), encoding='utf-8') as f:
        return json.load(f)


def load_subjects():
    with open(os.path.join(DATA, 'subjects.json'), encoding='utf-8') as f:
        return json.load(f)


def load_subjects_master():
    with open(os.path.join(DATA, 'subjects_master.json'), encoding='utf-8') as f:
        return json.load(f)
