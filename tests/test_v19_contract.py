import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class V19ContractTests(unittest.TestCase):
    def test_contract_is_hash_pinned_and_matches_expected_authority_schema(self):
        contract = json.loads((ROOT / 'data' / 'v19_authority_contract.json').read_text(encoding='utf-8'))
        source = ROOT / 'data' / 'official_bundle_snapshot' / 'main-LYmsSOQ5.js'
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), contract['source_sha256'])
        self.assertEqual(contract['source_sha256'], 'ab30934de0ae28caa5988dea17f29088f1ddda2cf961458db9b022aee5a8a47d')
        self.assertEqual(contract['exact_keys']['RULE_STATE_KEYS'], ['schemaVersion', 'rulesetVersion', 'position', 'pieceIdentity', 'cardState'])
        self.assertEqual(contract['authority_ruleset'], 'augment-authoritative-cards-v19')
        self.assertEqual(contract['exact_keys']['CARD_STATE_V2_KEYS'], ['schemaVersion', 'gameId', 'profile', 'board', 'pieces', 'inventories', 'draft', 'effects', 'pending', 'rng', 'salts'])
        for symbol in ['assertAuthoritativeCardRuleStateV2', 'applyAuthoritativeCardRuleActionV2', 'applyV19CardAction', 'cardSelectionContractV19']:
            self.assertTrue(contract['entrypoints'][symbol]['source_lines'], symbol)

    def test_contract_separates_move_card_and_selection_shapes(self):
        contract = json.loads((ROOT / 'data' / 'v19_authority_contract.json').read_text(encoding='utf-8'))
        actions = contract['actions']
        self.assertEqual(actions['piece_move']['payload_exact_keys'], ['from', 'to', 'promotion'])
        self.assertEqual(actions['card_action']['payload_exact_keys'], ['cardInstanceId', 'selection'])
        self.assertEqual(actions['selection']['kinds'], ['none', 'squares', 'choice', 'squares_and_choice'])
        self.assertIn('cardSelectionContractV19', actions['selection']['card_specific_contract'])

if __name__ == '__main__':
    unittest.main()
