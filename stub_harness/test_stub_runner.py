import importlib.util
from pathlib import Path
import unittest

P = Path(__file__).with_name('stub_runner.py')
spec = importlib.util.spec_from_file_location('stub_runner', P)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class Response:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self.data = body


class StubRunnerTests(unittest.TestCase):
    def test_injected_adapter_runs_get_only_and_records_digest(self):
        data = runner.harness.load_manifest()
        profile, _ = runner.harness.select_profile(data, 'r-1', 1)
        calls = []

        def adapter(method, route, fixture):
            calls.append((method, route, fixture))
            return Response(200, (route + ':' + fixture['fixture_type']).encode())

        results = runner.run_profile(data, profile, adapter)
        self.assertEqual(len(results), len(data['required_stubs']))
        self.assertEqual(len(calls), len(data['required_stubs']))
        self.assertTrue(all(method == 'GET' for method, _, _ in calls))
        self.assertTrue(all(len(row['response_sha256']) == 64 for row in results))

    def test_unexpected_status_fails_closed(self):
        data = runner.harness.load_manifest()
        profile, _ = runner.harness.select_profile(data, 'r-1', 1)

        def adapter(method, route, fixture):
            return Response(503, b'unavailable')

        with self.assertRaisesRegex(AssertionError, 'returned 503'):
            runner.run_profile(data, profile, adapter)

    def test_non_callable_adapter_rejected(self):
        data = runner.harness.load_manifest()
        profile, _ = runner.harness.select_profile(data, 'r-1', 1)
        with self.assertRaisesRegex(TypeError, 'adapter must be callable'):
            runner.run_profile(data, profile, None)


    def test_module_adapter_loads_and_runs_all_profiles(self):
        adapter = runner._load_adapter('stub_harness.fake_adapter:adapter')
        data = runner.harness.load_manifest()
        for sequence in (1, 2, 3):
            profile, _ = runner.harness.select_profile(data, f'cli-{sequence}', sequence)
            results = runner.run_profile(data, profile, adapter)
            self.assertEqual(len(results), len(data['required_stubs']))
            self.assertTrue(all(row['status'] == 200 for row in results))


if __name__ == '__main__':
    unittest.main()
