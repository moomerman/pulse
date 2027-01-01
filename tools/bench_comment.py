#!/usr/bin/env python3
"""Shows what tools/bench.py has found as a comment on the pull request: one, which every push writes anew.

usage: python3 tools/bench_comment.py OUT        in the job "Show the games" of .github/workflows/checks.yml

OUT has report.md and pictures/. A comment can only show pictures that have an address, so they go to the branch `game-pictures`, which has nothing else and
no history: one commit, with a folder for each of the last pull requests. Nothing is built from it, and the site does not know it.

It needs GH_TOKEN, REPO (owner/name), PR, its number, and SHA, its last commit. PLAY_URL is where the page to play on is, if there is one.
"""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BRANCH = 'game-pictures'
# Older pull requests lose their pictures, so that the branch stays small.
KEPT = 40
MARK = '<!-- tools/bench_comment.py -->'


def git(*args, cwd, may_fail=False):
    done = subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True)
    if done.returncode and not may_fail:
        sys.exit(f'git {args[0]} failed: {done.stderr.strip()}')
    return done.stdout.strip() if done.returncode == 0 else None


def push_pictures(pictures, repo, number, folder):
    """Puts them in pr-NUMBER/FOLDER of the branch."""
    token = base64.b64encode(f'x-access-token:{os.environ["GH_TOKEN"]}'.encode()).decode()
    with tempfile.TemporaryDirectory() as temp:
        git('init', '-q', cwd=temp)
        git('config', 'http.https://github.com/.extraheader', f'AUTHORIZATION: basic {token}', cwd=temp)
        git('config', 'user.name', 'github-actions[bot]', cwd=temp)
        git('config', 'user.email', '41898282+github-actions[bot]@users.noreply.github.com', cwd=temp)
        git('remote', 'add', 'origin', f'https://github.com/{repo}.git', cwd=temp)
        for turn in range(6):
            # Another pull request may do the same right now: then the push is refused, and it looks again.
            time.sleep(turn * 3)
            there = git('ls-remote', 'origin', f'refs/heads/{BRANCH}', cwd=temp).split('\t')[0]
            if there:
                git('fetch', '-q', '--depth', '1', 'origin', there, cwd=temp)
                git('checkout', '-q', '-f', '--detach', there, cwd=temp)
            mine = Path(temp) / f'pr-{number}'
            shutil.rmtree(mine, ignore_errors=True)
            shutil.copytree(pictures, mine / folder)
            (Path(temp) / 'README.md').write_text('Pictures for the comments on pull requests. tools/bench_comment.py writes this branch, and takes the oldest away.\n')
            for old in sorted(Path(temp).glob('pr-*'), key=lambda p: -int(p.name[3:]))[KEPT:]:
                shutil.rmtree(old)
            git('add', '-A', cwd=temp)
            commit = git('commit-tree', git('write-tree', cwd=temp), '-m', 'Pictures of the games', cwd=temp)
            if git('push', '-q', f'--force-with-lease=refs/heads/{BRANCH}:{there}', 'origin', f'{commit}:refs/heads/{BRANCH}', cwd=temp, may_fail=True) is not None:
                return
        sys.exit(f'cannot push to {BRANCH}')


def api(method, path, body=None):
    done = subprocess.run(['gh', 'api', '-X', method, path, *(['--input', '-'] if body else [])], input=json.dumps(body) if body else None, capture_output=True, text=True)
    if done.returncode:
        sys.exit(f'{method} {path} failed: {done.stderr.strip()}')
    return json.loads(done.stdout)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = Path(sys.argv[1])
    repo, number, sha = os.environ['REPO'], os.environ['PR'], os.environ['SHA'][:10]
    text = (out / 'report.md').read_text(encoding='utf-8')
    if any((out / 'pictures').glob('*.png')):
        # A new address for each push, or an old picture might be shown from somebody's cache.
        push_pictures(out / 'pictures', repo, number, sha)
    text = re.sub(r'\]\(pictures/', f'](https://raw.githubusercontent.com/{repo}/{BRANCH}/pr-{number}/{sha}/', text)
    play = os.environ.get('PLAY_URL', '')
    text = text.replace('@PLAY@', f'**[Play them with this change]({play})** in a browser with WebGPU. The page needs you to be signed in to GitHub, and is there for 30 days.' if play else '')
    body = {'body': f'{MARK}\n{text}\n<sub>For {sha}.</sub>'}

    page = 1
    while comments := api('GET', f'repos/{repo}/issues/{number}/comments?per_page=100&page={page}'):
        for c in comments:
            if c['user']['type'] == 'Bot' and c['body'].startswith(MARK):
                return api('PATCH', f'repos/{repo}/issues/comments/{c["id"]}', body)
        page += 1
    api('POST', f'repos/{repo}/issues/{number}/comments', body)


if __name__ == '__main__':
    main()
