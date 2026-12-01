import json
from pathlib import Path
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from jobs import Jobs


class JobTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.workspace = self.base / 'workspace'
        self.workspace.mkdir()
        self.jobs = Jobs(self.workspace, self.base / 'jobs', max_output=1024)

    def tearDown(self):
        for job_id in list(self.jobs.active):
            self.jobs.cancel(job_id)
            self.finish(job_id)
        self.temporary.cleanup()

    def finish(self, job_id):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            result = self.jobs.get(job_id)
            if result['status'] != 'running':
                return result
            time.sleep(0.02)
        self.fail('job did not terminate')

    def test_command_writes_workspace_and_reports_exit(self):
        job = self.jobs.start([sys.executable, '-c',
            "from pathlib import Path; Path('result').write_text('ok'); print('done')"])
        result = self.finish(job['id'])
        self.assertEqual((self.workspace / 'result').read_text(), 'ok')
        self.assertEqual(result['status'], 'succeeded')
        self.assertEqual(result['exit_code'], 0)
        self.assertEqual(result['output'], 'done\n')

    def test_failed_command_is_not_success(self):
        job = self.jobs.start([sys.executable, '-c', 'raise SystemExit(7)'])
        result = self.finish(job['id'])
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['exit_code'], 7)

    def test_timeout_and_cancel_release_capacity(self):
        first = self.jobs.start([sys.executable, '-c', 'import time; time.sleep(60)'], timeout=1)
        second = self.jobs.start([sys.executable, '-c', 'import time; time.sleep(60)'])
        with self.assertRaises(ValueError):
            self.jobs.start([sys.executable, '-c', 'pass'])
        self.jobs.cancel(second['id'])
        self.assertEqual(self.finish(second['id'])['status'], 'failed')
        self.assertEqual(self.finish(first['id'])['status'], 'timed_out')
        self.assertEqual(self.jobs.active, {})

    def test_log_is_bounded_and_windowed(self):
        job = self.jobs.start([sys.executable, '-c', "print('x' * 100000)"])
        result = self.finish(job['id'])
        self.assertTrue(result['truncated'])
        self.assertEqual(result['output_bytes'], 1024)
        window = self.jobs.get(job['id'], offset=100, limit=17)
        self.assertEqual(window['output'], 'x' * 17)
        self.assertEqual(window['next_offset'], 117)

    def test_cwd_escape_and_symlink_are_rejected(self):
        (self.workspace / 'escape').symlink_to(self.base)
        for cwd in ['..', str(self.base), 'escape']:
            with self.subTest(cwd=cwd), self.assertRaises(ValueError):
                self.jobs.start([sys.executable, '-c', 'pass'], cwd=cwd)

    def test_bad_arguments_and_identifiers(self):
        for args in [[], 'pwd', [None], ['echo', '\x00']]:
            with self.assertRaises(ValueError):
                self.jobs.start(args)
        for value in [0, 3601, True]:
            with self.assertRaises(ValueError):
                self.jobs.start(['pwd'], timeout=value)
        with self.assertRaises(ValueError):
            self.jobs.get('../secrets')

    def test_running_job_marked_interrupted_after_restart(self):
        job_id = 'a' * 32
        path = self.base / 'jobs' / (job_id + '.json')
        path.write_text(json.dumps({'id': job_id, 'status': 'running'}))
        recovered = Jobs(self.workspace, self.base / 'jobs')
        self.assertEqual(recovered.get(job_id)['status'], 'interrupted')


if __name__ == '__main__':
    unittest.main()
