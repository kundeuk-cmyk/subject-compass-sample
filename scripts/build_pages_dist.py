"""Build public-only GitHub Pages distribution directory (build/pages_dist).

Separates public static runtime assets from development scripts, tests, docs,
caches, and .env configuration so sensitive/dev files are never served on GitHub Pages.
"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
DIST = os.path.join(BASE, 'build', 'pages_dist')

PUBLIC_ROOT_FILES = [
    'index.html',
    'schools.html',
    'universities.html',
    'planner.html',
    'grades.html',
    'my-plan.html',
    'guide.html',
    'sitemap.xml',
    'robots.txt',
]
PUBLIC_DIRS = ['css', 'js', 'data']
FORBIDDEN_NAMES = {'.env', '.env.example', 'AGENTS.md', 'package.json', 'package-lock.json'}
FORBIDDEN_EXTS = {'.py', '.md', '.pdf', '.hwp', '.hwpx', '.pyc', '.log', '.bak', '.tmp', '.bat', '.cmd', '.ps1'}
FORBIDDEN_DIRS = {'scripts', 'tests', 'docs', 'build', 'out', 'node_modules', '.git', '.github', '__pycache__'}


def read_env_secret():
    env_path = os.path.join(BASE, '.env')
    if not os.path.exists(env_path):
        return ''
    with open(env_path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            k, v = line.split('=', 1)
            if k.strip() == 'NEIS_API_KEY':
                return v.strip().strip('"').strip("'")
    return ''


def ignore_non_public(_dir, names):
    ignored = set()
    for n in names:
        if n in FORBIDDEN_DIRS or n in FORBIDDEN_NAMES:
            ignored.add(n)
        elif n.startswith('.') or os.path.splitext(n)[1].lower() in FORBIDDEN_EXTS:
            ignored.add(n)
    return ignored


def build_dist():
    if os.path.exists(DIST):
        shutil.rmtree(DIST)
    os.makedirs(DIST, exist_ok=True)

    for rel in PUBLIC_ROOT_FILES:
        src = os.path.join(BASE, rel)
        assert os.path.exists(src), f'Missing required public file: {rel}'
        shutil.copy2(src, os.path.join(DIST, rel))

    with open(os.path.join(DIST, '.nojekyll'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('')

    for d in PUBLIC_DIRS:
        src_d = os.path.join(BASE, d)
        assert os.path.isdir(src_d), f'Missing required public directory: {d}'
        shutil.copytree(src_d, os.path.join(DIST, d), ignore=ignore_non_public)

    # Audit built bundle
    secret = read_env_secret()
    file_count = 0
    total_bytes = 0
    for root, dirs, files in os.walk(DIST):
        for dn in dirs:
            assert dn not in FORBIDDEN_DIRS, f'Forbidden dir in dist: {dn}'
        for fn in files:
            rel_p = os.path.relpath(os.path.join(root, fn), DIST).replace('\\', '/')
            if fn != '.nojekyll':
                assert not fn.startswith('.'), f'Hidden file leaked into dist: {rel_p}'
            assert fn not in FORBIDDEN_NAMES, f'Forbidden file leaked into dist: {rel_p}'
            assert os.path.splitext(fn)[1].lower() not in FORBIDDEN_EXTS, f'Forbidden ext in dist: {rel_p}'
            full_p = os.path.join(root, fn)
            sz = os.path.getsize(full_p)
            file_count += 1
            total_bytes += sz
            if secret and sz > 0:
                with open(full_p, 'rb') as fp:
                    blob = fp.read()
                assert secret.encode('utf-8') not in blob, f'NEIS_API_KEY leaked into {rel_p}'

    print(f'PAGES_DIST_OK: files={file_count}, bytes={total_bytes}, leak_count=0, path={DIST}')
    return {'files': file_count, 'bytes': total_bytes, 'dist': DIST}


if __name__ == '__main__':
    build_dist()
