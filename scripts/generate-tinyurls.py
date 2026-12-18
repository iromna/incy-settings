import getpass
import json
import re
import secrets
import subprocess
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from validate import ROOT, load_profiles, sections

API = 'https://api.tinyurl.com/create'
BUTTON = re.compile(r'\n\n\[⬇️ Установить\]\(https://tinyurl\.com/[^\s)]+\)')


def shorten(token, link, alias):
    request = Request(API, data=json.dumps({'url': link, 'domain': 'tinyurl.com', 'alias': alias}).encode(),
                      headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json',
                               'Accept': 'application/json'}, method='POST')
    try:
        with urlopen(request, timeout=30) as response:
            result = json.load(response)
    except HTTPError as error:
        raise ValueError(f'TinyURL HTTP {error.code}: could not create {alias}') from None
    data = result.get('data') or {}
    short = data.get('tiny_url')
    if result.get('code') != 0 or short != 'https://tinyurl.com/' + alias or data.get('url') != link:
        raise ValueError('TinyURL did not confirm the requested destination and alias')
    return short


def main():
    subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/generate-links.py'), '--check'], check=True)
    subprocess.run([sys.executable, '-I', str(ROOT / 'scripts/validate.py')], check=True)
    profiles = load_profiles()
    version = input('Profile version (e.g. 2.213): ').strip().removeprefix('v').replace('.', '-')
    if not re.fullmatch(r'[0-9]+(?:-[0-9]+)*', version):
        raise ValueError('Invalid version')
    jobs = []
    for filename in ('autoupdate.md', 'one-time.md'):
        path = ROOT / 'routing' / filename
        source, matches = sections(path)
        for name, match in zip(profiles, matches):
            existing = BUTTON.match(source, match.end())
            default = f'iromna-is-{name}-' + ('auto' if filename == 'autoupdate.md' else 'v' + version)
            default += '-' + secrets.token_hex(6)[:11]
            if existing and filename == 'autoupdate.md':
                default = existing.group().split('tinyurl.com/')[1][:-1]
            alias = input(f'{filename} / {name} [{default}] (skip: -): ').strip() or default
            if alias == '-':
                continue
            if existing and filename == 'autoupdate.md' and existing.group().endswith('/' + alias + ')'):
                print('Existing auto-update link retained')
                continue
            if not re.fullmatch(r'[A-Za-z0-9_-]+', alias):
                raise ValueError('Invalid alias')
            jobs.append((path, source, match.end(), existing.end() if existing else match.end(), match.group(2), alias))
    if not jobs:
        return
    if len({job[-1] for job in jobs}) != len(jobs):
        raise ValueError('Duplicate aliases')
    if input('Create these TinyURL links? [y/N]: ').lower() != 'y':
        return
    token = getpass.getpass('TinyURL API token: ').strip()
    if not token:
        raise ValueError('Empty token')
    changes = {}
    for path, source, start, end, link, alias in jobs:
        short = shorten(token, link, alias)
        print(short, flush=True)
        changes.setdefault(path, (source, []))[1].append((start, end, '\n\n[⬇️ Установить](' + short + ')'))
    try:
        for path, (source, edits) in changes.items():
            for start, end, replacement in reversed(edits):
                source = source[:start] + replacement + source[end:]
            path.write_bytes(source.encode('utf-8'))
        subprocess.run([sys.executable, '-I', str(ROOT / 'scripts/validate.py')], check=True)
        subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/generate-links.py'), '--check'], check=True)
    except Exception:
        for path, (source, _) in changes.items():
            path.write_bytes(source.encode('utf-8'))
        raise


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error))
