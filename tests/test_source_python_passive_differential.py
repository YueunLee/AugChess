"""Destination-level differential checks for six newly ported passive cards.

The reference is the supplied bundle's legacy worker move generator, not an online
browser session nor the separately structured V19 authoritative state engine.
Promotion-choice representation differs between these two paths, so these tests
compare source squares/destinations and retain separate local tests for promotion.
"""
import json
import subprocess
import unittest
from pathlib import Path
from augment_chess.engine import state_from_dict, generate_actions

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = {
    'retreat': ({'white': ['retreat'], 'black': []}, 'd4', [('a1','K','white'),('h8','K','black'),('d4','P','white'),('e3','P','black')]),
    'sprint': ({'white': ['sprint'], 'black': []}, 'a2', [('a1','K','white'),('h8','K','black'),('a2','P','white')]),
    'leap': ({'white': ['leap'], 'black': []}, 'd4', [('a1','K','white'),('h8','K','black'),('d4','P','white'),('d5','P','black')]),
    'early-promotion': ({'white': ['early-promotion'], 'black': []}, 'a5', [('h1','K','white'),('h8','K','black'),('a5','P','white')]),
    'fast-growth': ({'white': ['fast-growth'], 'black': []}, 'a4', [('h1','K','white'),('h8','K','black'),('a4','P','white')]),
    'geneva-convention': ({'white': [], 'black': ['geneva-convention']}, 'd4', [('a1','K','white'),('h8','K','black'),('d4','Q','white'),('e5','P','black')]),
}

def python_destinations(cards, from_square, pieces):
    raw = {
        'board': {sq: {'kind': kind, 'color': color, 'has_moved': False} for sq, kind, color in pieces},
        'turn': 'white', 'castling': '',
        'cards': {color: [{'id': cid, 'used': False, 'acquired_turn_count': 0} for cid in ids] for color, ids in cards.items()},
    }
    state = state_from_dict(raw)
    return sorted({a['to'] for a in generate_actions(state) if a.get('type') == 'move' and a.get('from') == from_square})

class SourcePythonPassiveDifferentialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        proc = subprocess.run(
            ['node', str(ROOT / 'scripts' / 'passive_move_differential.cjs')],
            cwd=ROOT, capture_output=True, text=True, timeout=120,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr or proc.stdout)
        cls.source = json.loads(proc.stdout)

    def test_six_new_passive_ports_match_source_worker_move_destinations(self):
        self.assertEqual(self.source['source_sha256'], 'ab30934de0ae28caa5988dea17f29088f1ddda2cf961458db9b022aee5a8a47d')
        source_cases = {row['id']: row for row in self.source['cases']}
        self.assertEqual(set(source_cases), set(FIXTURES))
        for cid, (cards, from_square, pieces) in FIXTURES.items():
            with self.subTest(card=cid):
                source_row = source_cases[cid]
                self.assertTrue(all(r['ok'] for r in source_row['initialization']))
                source_destinations = source_row['sources'][0]['destinations']
                self.assertEqual(source_destinations, python_destinations(cards, from_square, pieces))

if __name__ == '__main__':
    unittest.main()
