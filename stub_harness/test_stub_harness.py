import importlib.util
from pathlib import Path
import unittest

P = Path(__file__).with_name('stub_harness.py')
spec = importlib.util.spec_from_file_location('stub_harness', P)
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)


class StubHarnessTests(unittest.TestCase):
    def test_all_profiles_validate_and_rotate_deterministically(self):
        data = h.load_manifest()
        for profile in data['profiles']:
            self.assertEqual(len(h.validate_profile(data, profile)), len(data['required_stubs']))
        seq = [h.select_profile(data, f'regression-{i}', i)[0]['id'] for i in (1, 2, 3, 4)]
        self.assertEqual(seq, ['stable-a', 'stable-b', 'stable-c', 'stable-a'])
        self.assertEqual(len(data['profiles']), 3)

    def test_missing_required_stub_fails_closed(self):
        data = h.load_manifest()
        with self.assertRaisesRegex(ValueError, 'required stub declarations missing'):
            h.validate_profile(data, {'id': 'broken', 'stubs': {}})

    def test_missing_route_fails_closed(self):
        data = h.load_manifest()
        profile = {'id': 'bad-route', 'stubs': dict(data['profiles'][0]['stubs'])}
        profile['stubs']['corpus.book'] = {
            'route': '/not-a-route', 'fixture': 'fixtures/genesis-book.json',
            'method': 'GET', 'expected_status': [200]
        }
        with self.assertRaisesRegex(ValueError, 'route absent from source inventory'):
            h.validate_profile(data, profile)

    def test_missing_fixture_fails_closed(self):
        data = h.load_manifest()
        profile = {'id': 'bad-fixture', 'stubs': dict(data['profiles'][0]['stubs'])}
        profile['stubs']['corpus.book'] = {
            'route': '/book/1', 'fixture': 'fixtures/does-not-exist.json',
            'method': 'GET', 'expected_status': [200]
        }
        with self.assertRaisesRegex(ValueError, 'fixture missing'):
            h.validate_profile(data, profile)

    def test_mutating_method_is_rejected(self):
        data = h.load_manifest()
        profile = {'id': 'bad-method', 'stubs': dict(data['profiles'][0]['stubs'])}
        profile['stubs']['corpus.book'] = dict(profile['stubs']['corpus.book'], method='POST')
        with self.assertRaisesRegex(ValueError, 'only GET'):
            h.validate_profile(data, profile)

    def test_path_converter_matches_multi_segment_route(self):
        self.assertTrue(h.route_matches('/gword/<path:key>', '/gword/lemma:abc/def'))
        self.assertTrue(h.route_matches('/gword/<path:key>', '/gword/H123'))
        self.assertFalse(h.route_matches('/gword/<path:key>', '/gword/'))

    def test_empty_regression_id_rejected(self):
        with self.assertRaisesRegex(ValueError, 'regression_id'):
            h.select_profile(h.load_manifest(), ' ', 1)


    def test_get_route_must_exist_in_method_map(self):
        data = h.load_manifest()
        profile = {'id': 'bad-get', 'stubs': dict(data['profiles'][0]['stubs'])}
        profile['stubs']['corpus.book'] = {
            'route': '/choice', 'fixture': 'fixtures/genesis-book.json',
            'method': 'GET', 'expected_status': [200]
        }
        with self.assertRaisesRegex(ValueError, 'method GET not allowed'):
            h.validate_profile(data, profile)

    def test_route_inventory_source_hash_mismatch_fails_closed(self):
        import json, tempfile
        data = h.load_manifest()
        original = h.ROUTE_INVENTORY
        payload = json.loads(original.read_text(encoding='utf-8'))
        payload['source_sha256'] = '0' * 64
        with tempfile.NamedTemporaryFile('w', suffix='.json') as tmp:
            json.dump(payload, tmp); tmp.flush()
            h.ROUTE_INVENTORY = Path(tmp.name)
            try:
                with self.assertRaisesRegex(ValueError, 'source hash mismatch'):
                    h.validate_profile(data, data['profiles'][0])
            finally:
                h.ROUTE_INVENTORY = original


if __name__ == '__main__':
    unittest.main()
