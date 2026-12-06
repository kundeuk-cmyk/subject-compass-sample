#!/usr/bin/env python3
"""Stage C (W2-04): Discover, fetch, and parse official 2028 admission plan & recommended-subject
PDFs from priority university admission portals using 2-level Playwright board/notice traversal + PyMuPDF.
"""
import hashlib
import json
import os
import re
import sys

import pymupdf
from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
BUILD = os.path.join(BASE, 'build')
CACHE_DIR = os.path.join(BUILD, 'univ_2028')
OUT_MANIFEST = os.path.join(BUILD, 'qa', 'w2_04_harvest_manifest.json')

TARGETS = [
    ('한국과학기술원', ['https://admission.kaist.ac.kr/undergraduate']),
    ('광주과학기술원', ['https://adm.gist.ac.kr', 'https://www.gist.ac.kr']),
    ('대구경북과학기술원', ['https://admission.dgist.ac.kr', 'https://www.dgist.ac.kr/adm/']),
    ('한국에너지공과대학교', ['https://admission.kentech.ac.kr']),
    ('국립부경대학교', ['https://iphak.pknu.ac.kr']),
    ('국립창원대학교', ['https://www.changwon.ac.kr/ipsi/main.do']),
    ('국립금오공과대학교', ['https://iphak.kumoh.ac.kr']),
    ('국립군산대학교', ['https://iphak.kunsan.ac.kr']),
    ('국립목포대학교', ['https://ipsi.mokpo.ac.kr']),
    ('국립순천대학교', ['https://www.sunchon.ac.kr/iphak/', 'https://iphak.sunchon.ac.kr']),
    ('국립한국해양대학교', ['https://ipsi.kmou.ac.kr', 'https://www.kmou.ac.kr']),
    ('국립경국대학교', ['https://ipsi.gknu.ac.kr', 'https://www.gknu.ac.kr']),
    ('국립목포해양대학교', ['https://ipsi.mmu.ac.kr', 'https://www.mmu.ac.kr']),
    ('서울교육대학교', ['https://sub.snue.ac.kr', 'https://admission.snue.ac.kr']),
    ('경인교육대학교', ['https://sub.ginue.ac.kr', 'https://www.ginue.ac.kr']),
    ('대구교육대학교', ['https://ipsi.dnue.ac.kr']),
    ('부산교육대학교', ['https://ipsi.bnue.ac.kr']),
    ('공주교육대학교', ['https://ipsi.gjue.ac.kr']),
    ('전주교육대학교', ['https://ipsi.jnue.kr']),
    ('청주교육대학교', ['https://ipsi.cje.ac.kr']),
    ('춘천교육대학교', ['https://ipsi.cnue.ac.kr']),
    ('숙명여자대학교', ['https://admission.sookmyung.ac.kr']),
    ('계명대학교', ['https://www.gokmu.ac.kr', 'https://iphak.kmu.ac.kr']),
    ('울산대학교', ['https://admission.ulsan.ac.kr']),
    ('인제대학교', ['https://iphak.inje.ac.kr']),
    ('동의대학교', ['https://ipsi.deu.ac.kr']),
    ('한동대학교', ['https://admissions.handong.edu']),
    ('한남대학교', ['https://ibsi.hannam.ac.kr']),
    ('대구가톨릭대학교', ['https://ibsi.cu.ac.kr']),
    ('대구대학교', ['https://ipsi.daegu.ac.kr']),
    ('대전대학교', ['https://ipsi.dju.ac.kr']),
    ('경찰대학', ['https://www.police.ac.kr/www/admission/admissionMain.do']),
]

NAV_RE = re.compile(r'공지사항|자료실|입학자료|시행계획|전형계획|전형안내|수시|권장과목|선택교과|입시자료|가이드|뉴스|모집요강')
TARGET_RE = re.compile(r'2028|권장과목|선택교과|전공연계|시행계획|전형계획|교과이수')


def score_link(text, href):
    t = (text or '') + ' ' + (href or '')
    s = 0
    if '2028' in t: s += 24
    if '권장과목' in t or '선택교과' in t or '전공연계' in t or '핵심과목' in t: s += 30
    if '시행계획' in t or '전형계획' in t: s += 20
    if re.search(r'\.pdf|download|filedown|attach|bbs.*down', t, re.I): s += 14
    if '2026' in t and '2028' not in t: s -= 15
    if '2025' in t and '2028' not in t: s -= 18
    return s


def inspect_pdf_bytes(data):
    try:
        doc = pymupdf.open(stream=data, filetype='pdf')
        n = doc.page_count
        texts = [doc[i].get_text() or '' for i in range(n)]
        full = '\n'.join(texts)
        has_2028 = '2028' in full
        kw_hits = len(re.findall(r'권장과목|핵심과목|전공연계|권장\s*이수|선택교과|교과이수\s*기준', full))
        rec_pages = [i + 1 for i, tx in enumerate(texts) if re.search(r'권장과목|핵심과목|전공연계|선택교과|권장\s*이수', tx)]
        doc.close()
        return {'pages': n, 'chars': len(full.strip()), 'has2028': has_2028, 'kwHits': kw_hits, 'recPages': rec_pages[:15]}
    except Exception as e:
        return {'error': str(e)[:100]}


def extract_links(page):
    try:
        return page.evaluate("""() => Array.from(document.querySelectorAll('a, area')).map(a => ({
            text: (a.innerText || a.textContent || a.title || a.getAttribute('aria-label') || '').replace(/\\s+/g, ' ').trim().slice(0, 120),
            href: a.href || a.getAttribute('href') || '',
            onclick: a.getAttribute('onclick') || ''
        }))""")
    except Exception:
        return []


def try_download_href(ctx, page, uni_name, cand):
    href = cand.get('href', '')
    if href and not href.startswith('javascript:'):
        try:
            r = ctx.request.get(href, timeout=15000)
            raw = r.body()
            if raw[:4] == b'%PDF':
                h = hashlib.sha1(href.encode()).hexdigest()[:10]
                fn = re.sub(r'[^\w가-힣.\-]+', '_', f'{uni_name}_{h}.pdf')
                fpath = os.path.join(CACHE_DIR, fn)
                with open(fpath, 'wb') as f:
                    f.write(raw)
                return {
                    'file': fn,
                    'title': cand.get('text') or fn,
                    'url': href,
                    'sourcePage': cand.get('from', ''),
                    'bytes': len(raw),
                    'info': inspect_pdf_bytes(raw),
                }
        except Exception:
            pass
    return None


def main():
    os.makedirs(CACHE_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(OUT_MANIFEST), exist_ok=True)
    results = {}
    if os.path.exists(OUT_MANIFEST):
        try:
            old = json.load(open(OUT_MANIFEST, encoding='utf-8'))
            # Keep only entries that actually downloaded PDFs
            results = {k: v for k, v in old.items() if v.get('pdfs')}
        except Exception:
            results = {}

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(ignore_https_errors=True, accept_downloads=True, viewport={'width': 1280, 'height': 900})
        page = ctx.new_page()

        for uni_name, urls in TARGETS:
            if uni_name in results and results[uni_name].get('pdfs'):
                continue
            entry = {'name': uni_name, 'visited': [], 'candidateLinks': [], 'pdfs': []}
            found_targets = []
            nav_queue = []
            seen_pages = set()

            for base_u in urls:
                try:
                    resp = page.goto(base_u, wait_until='domcontentloaded', timeout=10000)
                    page.wait_for_timeout(1200)
                    cur_u = page.url
                    seen_pages.add(cur_u)
                    entry['visited'].append({'url': cur_u, 'status': resp.status if resp else None})
                    for lk in extract_links(page):
                        href = lk['href']
                        if not href or href.startswith(('javascript:', 'mailto:', 'tel:', '#')):
                            continue
                        if TARGET_RE.search(lk['text'] + ' ' + href):
                            found_targets.append((score_link(lk['text'], href), lk['text'], href, cur_u))
                        elif NAV_RE.search(lk['text'] + ' ' + href) and href not in seen_pages:
                            nav_queue.append(href)
                    if nav_queue or found_targets:
                        break
                except Exception as e:
                    entry['visited'].append({'url': base_u, 'error': str(e)[:70]})

            # Level 1: inspect top 5 navigation/notice pages
            post_queue = []
            for nu in nav_queue[:5]:
                if nu in seen_pages:
                    continue
                seen_pages.add(nu)
                try:
                    page.goto(nu, wait_until='domcontentloaded', timeout=9000)
                    page.wait_for_timeout(700)
                    for lk in extract_links(page):
                        href = lk['href']
                        if not href or href.startswith(('javascript:', 'mailto:', 'tel:', '#')):
                            continue
                        txt_href = lk['text'] + ' ' + href
                        if TARGET_RE.search(txt_href):
                            sc = score_link(lk['text'], href)
                            found_targets.append((sc, lk['text'], href, page.url))
                            if not re.search(r'\.pdf|download|filedown', txt_href, re.I) and href not in seen_pages:
                                post_queue.append(href)
                except Exception:
                    pass

            # Level 2: visit post detail pages for 2028/권장과목 notices to extract PDF attachments
            for pu in post_queue[:4]:
                if pu in seen_pages:
                    continue
                seen_pages.add(pu)
                try:
                    page.goto(pu, wait_until='domcontentloaded', timeout=9000)
                    page.wait_for_timeout(600)
                    for lk in extract_links(page):
                        href = lk['href']
                        if not href or href.startswith(('javascript:', '#')):
                            continue
                        if re.search(r'\.pdf|down|file|attach', lk['text'] + ' ' + href, re.I) or TARGET_RE.search(lk['text']):
                            found_targets.append((score_link(lk['text'], href) + 15, lk['text'], href, page.url))
                except Exception:
                    pass

            found_targets.sort(key=lambda x: x[0], reverse=True)
            seen_href = set()
            for sc, tx, href, frm in found_targets:
                if href in seen_href:
                    continue
                seen_href.add(href)
                entry['candidateLinks'].append({'score': sc, 'text': tx, 'href': href, 'from': frm})
                if len(entry['candidateLinks']) >= 8:
                    break

            for cand in entry['candidateLinks'][:6]:
                pdf_rec = try_download_href(ctx, page, uni_name, cand)
                if pdf_rec:
                    entry['pdfs'].append(pdf_rec)

            results[uni_name] = entry
            print(f"[{len(results)}/{len(TARGETS)}] {uni_name}: links={len(entry['candidateLinks'])}, pdfs={len(entry['pdfs'])}", flush=True)
            with open(OUT_MANIFEST + '.tmp', 'w', encoding='utf-8') as f:
                json.dump(results, f, ensure_ascii=False, indent=2)
            os.replace(OUT_MANIFEST + '.tmp', OUT_MANIFEST)

        browser.close()

    with_pdfs = sum(1 for v in results.values() if v.get('pdfs'))
    print(f'DONE: probed {len(results)} universities, downloaded PDFs for {with_pdfs}')


if __name__ == '__main__':
    main()
