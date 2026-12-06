#!/usr/bin/env python3
"""W5-02: 7개 독립 페이지 SEO 정적 자산(sitemap.xml, robots.txt) 생성 및 메타·구조 검증."""
import argparse
import datetime
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
PAGES = ['index.html', 'schools.html', 'universities.html', 'planner.html', 'grades.html', 'my-plan.html', 'guide.html']
DEFAULT_BASE_URL = 'https://kundeuk-cmyk.github.io/subject-compass-sample'


def expected_url(fname, base_url=DEFAULT_BASE_URL):
    b = str(base_url).rstrip('/')
    return f'{b}/' if fname == 'index.html' else f'{b}/{fname}'


def verify_html_seo(base_url=DEFAULT_BASE_URL):
    titles = set()
    descs = set()
    canonicals = {}
    for fname in PAGES:
        path = os.path.join(BASE, fname)
        assert os.path.exists(path), f'missing page: {fname}'
        html = open(path, encoding='utf-8').read()
        t_m = re.search(r'<title>(.*?)</title>', html, re.S)
        d_m = re.search(r'<meta\s+name="description"\s+content="(.*?)"', html, re.S)
        c_m = re.search(r'<link\s+rel="canonical"\s+href="(.*?)"', html, re.S)
        og_m = re.search(r'<meta\s+property="og:title"\s+content="(.*?)"', html, re.S)
        ld_matches = re.findall(r'<script\s+type="application/ld\+json">(.*?)</script>', html, re.S)
        assert t_m and t_m.group(1).strip(), f'{fname} missing <title>'
        assert d_m and len(d_m.group(1).strip()) >= 20, f'{fname} missing description'
        assert c_m and c_m.group(1).strip().startswith('https://'), f'{fname} missing <link rel="canonical">'
        assert og_m and og_m.group(1).strip(), f'{fname} missing og:title'
        assert ld_matches, f'{fname} missing JSON-LD'

        exp_canon = expected_url(fname, base_url)
        actual_canon = c_m.group(1).strip()
        assert actual_canon == exp_canon, f'{fname} canonical mismatch: {actual_canon} != {exp_canon}'

        for idx, raw_ld in enumerate(ld_matches):
            try:
                ld_obj = json.loads(raw_ld.strip())
            except json.JSONDecodeError as e:
                raise AssertionError(f'{fname} invalid JSON-LD #{idx+1}: {e}')
            assert isinstance(ld_obj, dict), f'{fname} JSON-LD #{idx+1} must be JSON object'
            assert ld_obj.get('@context') and ld_obj.get('@type'), f'{fname} JSON-LD #{idx+1} missing @context/@type'
            assert ld_obj.get('name') or ld_obj.get('headline'), f'{fname} JSON-LD #{idx+1} missing name'

        t = t_m.group(1).strip()
        d = d_m.group(1).strip()
        assert t not in titles, f'duplicate title on {fname}: {t}'
        assert d not in descs, f'duplicate description on {fname}'
        assert actual_canon not in canonicals.values(), f'duplicate canonical on {fname}: {actual_canon}'
        titles.add(t)
        descs.add(d)
        canonicals[fname] = actual_canon
    return canonicals


def verify_sitemap_and_robots(canonicals, base_url=DEFAULT_BASE_URL):
    sm_path = os.path.join(BASE, 'sitemap.xml')
    rb_path = os.path.join(BASE, 'robots.txt')
    assert os.path.exists(sm_path), 'missing sitemap.xml'
    assert os.path.exists(rb_path), 'missing robots.txt'

    sm_text = open(sm_path, encoding='utf-8').read()
    try:
        root = ET.fromstring(sm_text)
    except ET.ParseError as e:
        raise AssertionError(f'sitemap.xml XML parse error: {e}')

    ns = {'sm': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
    locs = []
    for url_el in root.findall('sm:url', ns):
        loc_el = url_el.find('sm:loc', ns)
        lm_el = url_el.find('sm:lastmod', ns)
        assert loc_el is not None and (loc_el.text or '').strip(), 'sitemap.xml <url> missing <loc>'
        assert lm_el is not None and re.fullmatch(r'\d{4}-\d{2}-\d{2}', (lm_el.text or '').strip()), (
            f'sitemap.xml invalid <lastmod>: {lm_el.text if lm_el is not None else None}'
        )
        locs.append(loc_el.text.strip())

    expected_locs = [canonicals[p] for p in PAGES]
    assert set(locs) == set(expected_locs) and len(locs) == len(PAGES), (
        f'sitemap.xml URLs mismatch: got={locs}, expected={expected_locs}'
    )

    rb_text = open(rb_path, encoding='utf-8').read()
    expected_sm_line = f'Sitemap: {str(base_url).rstrip("/")}/sitemap.xml'
    assert expected_sm_line in rb_text, f'robots.txt missing "{expected_sm_line}"'


def build_seo_files(base_url=DEFAULT_BASE_URL, lastmod=None):
    lm = lastmod or datetime.date.today().isoformat()
    b = str(base_url).rstrip('/')
    urls = []
    for p in PAGES:
        loc = expected_url(p, b)
        prio = '1.0' if p == 'index.html' else '0.8'
        urls.append(f'  <url>\n    <loc>{loc}</loc>\n    <lastmod>{lm}</lastmod>\n    <priority>{prio}</priority>\n  </url>')
    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + '\n'.join(urls) + '\n</urlset>\n'
    robots = f'User-agent: *\nAllow: /\n\nSitemap: {b}/sitemap.xml\n'

    with open(os.path.join(BASE, 'sitemap.xml'), 'w', encoding='utf-8') as f:
        f.write(sitemap)
    with open(os.path.join(BASE, 'robots.txt'), 'w', encoding='utf-8') as f:
        f.write(robots)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--verify', action='store_true')
    ap.add_argument('--base-url', default=DEFAULT_BASE_URL)
    ap.add_argument('--lastmod', default=None, help='YYYY-MM-DD (기본 오늘 날짜)')
    args = ap.parse_args()
    canonicals = verify_html_seo(base_url=args.base_url)
    if not args.verify:
        build_seo_files(base_url=args.base_url, lastmod=args.lastmod)
    verify_sitemap_and_robots(canonicals, base_url=args.base_url)
    print(f'OK — W5-02 SEO assets & 7-page metadata verified ({len(PAGES)} canonical URLs, JSON-LD, XML sitemap, robots.txt)')


if __name__ == '__main__':
    main()
