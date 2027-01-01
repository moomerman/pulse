#!/usr/bin/env python3
"""Solves the levels of examples/bloom in the fewest pushes, and writes the solutions into its levels.blood. Run it after changing a level.

What it writes says how many pushes earn a golden flower, and is what "Show me how" plays. The names of the levels stay. It fails if a level
cannot be solved.

usage: python3 -I tools/solve_bloom.py examples/bloom
"""
import heapq
import json
import re
import sys
from multiprocessing import Pool
from pathlib import Path

WAYS = {'l': (-1, 0), 'r': (1, 0), 'u': (0, -1), 'd': (0, 1)}


def read(path):
    """The floor, the places in the sun, the pots and the gardener."""
    room = next(t for t in json.loads(path.read_text())['things'] if t.get('name') == 'room')
    floor, sun, pots, gardener = set(), set(), set(), None
    for y, row in enumerate(room['rows']):
        for x, letter in enumerate(row):
            tile = room['key'].get(letter, '')
            if tile in ('', 'wall'):
                continue
            floor.add((x, y))
            if tile == 'sun' or tile.endswith('in the sun'):
                sun.add((x, y))
            if tile.startswith('pot'):
                pots.add((x, y))
            if tile.startswith('gardener'):
                gardener = (x, y)
    if gardener is None or len(pots) != len(sun) or not pots:
        sys.exit(f'{path.name}: it needs a gardener, and as many pots as places in the sun')
    return floor, sun, frozenset(pots), gardener


def useful(floor, sun):
    """The places from which a pot can still get into the sun."""
    found, todo = set(sun), list(sun)
    while todo:
        x, y = todo.pop()
        for dx, dy in WAYS.values():
            a, b = (x + dx, y + dy), (x + 2 * dx, y + 2 * dy)
            if a in floor and b in floor and a not in found:
                found.add(a)
                todo.append(a)
    return found


def solve(path):
    """The fewest pushes, and of those ways the fewest steps: `l`, `r`, `u` and `d`, in capitals where a pot is pushed."""
    floor, sun, pots, gardener = read(path)
    good = useful(floor, sun)
    start = (gardener, pots)
    best, before = {start: (0, 0)}, {}
    queue, n = [(0, 0, 0, start)], 0
    while queue:
        pushes, steps, _, state = heapq.heappop(queue)
        if best[state] < (pushes, steps):
            continue
        (x, y), pots = state
        if pots == sun:
            way = []
            while state in before:
                state, letter = before[state]
                way.append(letter)
            return ''.join(reversed(way))
        for letter, (dx, dy) in WAYS.items():
            to = (x + dx, y + dy)
            if to not in floor:
                continue
            after, cost = pots, 0
            if to in pots:
                beyond = (to[0] + dx, to[1] + dy)
                if beyond not in good or beyond in pots:
                    continue
                after, cost, letter = (pots - {to}) | {beyond}, 1, letter.upper()
            following, price = (to, after), (pushes + cost, steps + 1)
            if following not in best or price < best[following]:
                best[following], before[following] = price, (state, letter)
                n += 1
                heapq.heappush(queue, (*price, n, following))
    sys.exit(f'{path.name}: nobody can solve it')


def main():
    folder = Path(sys.argv[1])
    source = folder / 'src' / 'levels.blood'
    levels = sorted(folder.glob('assets/level_*.scene'))
    with Pool() as pool:
        solutions = pool.map(solve, levels, chunksize=1)
    lines = source.read_text().split('\n')
    at = [i for i, line in enumerate(lines) if re.search(r'solution: "[a-zA-Z]*"', line)]
    if len(at) != len(levels):
        sys.exit(f'{source} names {len(at)} levels, and there are {len(levels)}')
    for i, name, solution in zip(at, levels, solutions):
        lines[i] = re.sub(r'solution: "[a-zA-Z]*"', f'solution: "{solution}"', lines[i])
        print(name.stem, sum(c.isupper() for c in solution), 'pushes,', len(solution), 'steps')
    source.write_text('\n'.join(lines))


main()
