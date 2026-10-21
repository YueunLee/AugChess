import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class CardPrerequisiteAuditTests(unittest.TestCase):
    def test_all_catalog_cards_have_a_distinct_source_runtime_status_and_fixture_plan(self):
        report = json.loads((ROOT / 'data' / 'card_prerequisite_validation.json').read_text(encoding='utf-8'))
        self.assertEqual(report['catalog_count'], 275)
        self.assertEqual(report['unique_ids'], 275)
        rows = report['cards']
        self.assertEqual(len({r['id'] for r in rows}), 275)
        for row in rows:
            with self.subTest(card=row['id']):
                self.assertIn(row['classification'], {
                    'source-transition-smoke-passed', 'prerequisite-fixture-required',
                    'default-fixture-candidates-rejected', 'disabled-by-source-catalog'
                })
                self.assertTrue(row['prerequisite_profile']['fixture_requirements'])
                self.assertIn('source_state_transition', row['test_matrix'])
                self.assertIn('legal_move_differential', row['test_matrix'])
                self.assertIn('win_loss_condition', row['test_matrix'])
                self.assertIn('card_interaction', row['test_matrix'])
        self.assertEqual(sum(report['status_counts'].values()), 275)
        self.assertEqual(report['status_counts']['disabled-by-source-catalog'], 4)
        self.assertEqual(report['status_counts']['source-transition-smoke-passed'], 248)

    def test_catalog_marks_python_handler_and_source_smoke_status_separately(self):
        data = json.loads((ROOT / 'data' / 'cards.json').read_text(encoding='utf-8'))
        self.assertEqual(len(data['cards']), 275)
        self.assertTrue(all('source_runtime_smoke_test' in row['implementation'] for row in data['cards']))
        implemented = [c for c in data['cards'] if c['implementation']['python_port_status'] == 'ported_with_local_unit_tests']
        self.assertEqual(len(implemented), 275)
        self.assertEqual(sum(c['implementation']['source_runtime_smoke_test']['passed'] for c in data['cards']), 248)

if __name__ == '__main__':
    unittest.main()
