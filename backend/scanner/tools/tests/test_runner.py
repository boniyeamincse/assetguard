import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.test import SimpleTestCase

from scanner.tools import Limits, StageInput, ToolFailed, ToolRun, read_object, runner

FAKE = Path(__file__).with_name('fake_tool.py')


class FakeAdapter:
    name = 'fake'

    def build_command(self, inputs, limits):
        return [str(FAKE), inputs.options['mode'], *inputs.options.get('arguments', ())]

    def parse_line(self, line):
        found = read_object(line, host=str, port=int)
        return found['host'], found['port']

    def is_success(self, exit_code, stderr):
        return exit_code == 0


def is_running(pid):
    try:
        state = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[0]
    except FileNotFoundError:
        return False
    return state != 'Z'


class RunnerTests(SimpleTestCase):
    def setUp(self):
        starts = mock.patch.object(runner.subprocess, 'Popen', side_effect=runner.subprocess.Popen)
        self.started = starts.start()
        self.addCleanup(starts.stop)
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        folder = mock.patch.object(tempfile, 'tempdir', self.folder.name)
        folder.start()
        self.addCleanup(folder.stop)

    def run_fake(self, mode, *targets, limits=None, **options):
        return ToolRun(
            FakeAdapter(),
            StageInput(targets, {'mode': mode, **options}),
            Limits(**{'seconds': 20, **(limits or {})}),
            program=sys.executable,
        )

    def collect(self, run, error=None):
        """The observations before the expected error."""
        found = []
        if error is None:
            found.extend(run)
        else:
            with self.assertRaisesRegex(ToolFailed, error) as failure:
                for item in run:
                    found.append(item)  # noqa: PERF402 - keep what came before the error
            self.assertNotIn('hunter2', str(failure.exception))
        self.assertEqual(os.listdir(self.folder.name), [], 'the private folder is removed')
        return found

    def test_targets_arrive_on_standard_input(self):
        targets = ('192.0.2.1', '-rce.example.com', '--output=/tmp/x', '$(id)', ';id')
        found = self.collect(self.run_fake('echo', *targets))
        self.assertEqual([host for host, _ in found], list(targets))

    def test_a_target_cannot_become_an_option_or_a_second_target(self):
        for target in ('a\nb', 'a b', '', 'a\0', 'a\u2028b'):
            with self.subTest(target=target), self.assertRaises(ValueError):
                list(self.run_fake('echo', target))
        with self.assertRaisesRegex(ValueError, 'must not be an argument'):
            list(self.run_fake('echo', '-x', arguments=['-x']))
        self.started.assert_not_called()

    def test_no_secret_is_visible(self):
        with mock.patch.dict(os.environ, {'DATABASE_URL': 'postgres://hunter2', 'SECRET_KEY': 'hunter2'}):
            [(answer, _)] = self.collect(self.run_fake('environment', arguments=['$HOME', '*']))
        environment, folder, arguments = json.loads(answer)
        environment.pop('LC_CTYPE', None)  # Python sets it for itself
        self.assertEqual(environment, {'HOME': folder, 'TMPDIR': folder})
        self.assertEqual(arguments, ['$HOME', '*'], 'there is no shell')

    def test_hang(self):
        for mode in ('hang', 'stubborn'):
            with self.subTest(mode), mock.patch.object(runner, 'GRACE', 0.3):
                begin = time.monotonic()
                found = self.collect(self.run_fake(mode, limits={'seconds': 1}), 'did not finish within 1 seconds')
                self.assertEqual(found, [('192.0.2.1', 80)], 'earlier results are kept')
                self.assertLess(time.monotonic() - begin, 5)

    def test_crash(self):
        run = self.run_fake('crash')
        with self.assertLogs('scanner', 'WARNING'):
            self.assertEqual(self.collect(run, r'stopped with an error \(code 3\)'), [('192.0.2.1', 80)])
        self.assertLessEqual(len(run.stderr), runner.STDERR_KEPT)

    def test_endless_output(self):
        for mode in ('endless', 'endless-line', 'endless-errors'):
            with self.subTest(mode):
                run = self.run_fake(mode, limits={'output_bytes': 500_000, 'line_bytes': 50_000})
                self.collect(run, 'more than the permitted amount')

    def test_lines_that_are_not_understood_are_counted(self):
        run = self.run_fake('mixed', limits={'line_bytes': 200_000})
        with self.assertLogs('scanner', 'WARNING'):
            found = self.collect(run)
        self.assertEqual([port for _, port in found], [80, 80, 3])
        self.assertEqual(run.bad_lines, 7)

    def test_long_lines_are_dropped_however_the_data_arrives(self):
        data = b'ok\n' + b'x' * 11 + b'\n' + b'y' * 10 + b'\nend'
        for step in (1, 5, 12, len(data)):
            with self.subTest(step=step):
                splitter = runner._Splitter(10)
                parts = [data[start : start + step] for start in range(0, len(data), step)]
                lines = [line for part in parts for line in splitter.add(part)] + list(splitter.rest())
                self.assertEqual((lines, splitter.too_long), ([b'ok', b'y' * 10, b'end'], 1))

    def test_children_are_stopped(self):
        [(_, child)] = self.collect(self.run_fake('children'))
        self.assertFalse(is_running(child))
        [(_, child)] = self.collect(self.run_fake('parent-waits', limits={'seconds': 1}), 'did not finish')
        self.assertFalse(is_running(child))

    def test_leaving_early_stops_the_tool(self):
        observations = iter(self.run_fake('parent-waits'))
        _, child = next(observations)
        self.assertTrue(is_running(child))
        observations.close()
        self.assertFalse(is_running(child))
        self.assertEqual(os.listdir(self.folder.name), [])

    def test_an_exception_from_tick_stops_the_tool_soon(self):
        begin = time.monotonic()

        def tick():
            if time.monotonic() - begin > 0.5:
                raise InterruptedError

        run = self.run_fake('parent-waits')
        run.tick = tick
        found = []
        with self.assertRaises(InterruptedError):
            found.extend(item for item in run if found.append(item) or False)
        self.assertLess(time.monotonic() - begin, 5)
        self.assertFalse(is_running(found[0][1]))
        self.assertEqual(os.listdir(self.folder.name), [])

    def test_folders_of_killed_workers_are_removed(self):
        ended = Path(self.folder.name, f'{runner.PREFIX}999999999-x')
        alive = Path(self.folder.name, f'{runner.PREFIX}{os.getpid()}-x')
        other = Path(self.folder.name, 'assetguard-test-media-x')
        for folder in (ended, alive, other):
            (folder / 'home').mkdir(parents=True)
        runner.remove_leftovers()
        self.assertEqual({path.name for path in Path(self.folder.name).iterdir()}, {alive.name, other.name})

    def test_memory_and_file_size(self):
        for mode, limits in (('memory', {'memory_bytes': 100_000_000}), ('file', {'file_bytes': 1_000_000})):
            with self.subTest(mode), self.assertLogs('scanner', 'WARNING'):
                self.assertEqual(self.collect(self.run_fake(mode, limits=limits), 'stopped with an error'), [])

    def test_missing_program(self):
        run = self.run_fake('echo')
        run.program = Path(self.folder.name, 'missing')
        self.collect(run, 'is not installed')
        run.program = Path(self.folder.name, 'broken')
        run.program.write_bytes(b'\0')  # and without the right to run it
        with self.assertLogs('scanner', 'WARNING'), self.assertRaisesRegex(ToolFailed, 'could not start'):
            list(run)

    def test_only_the_runner_starts_programs(self):
        pattern = re.compile(r'^\s*(import|from) subprocess|os\.(system|popen|exec|spawn)', re.MULTILINE)
        users = {
            path.relative_to(settings.BASE_DIR).as_posix()
            for path in Path(settings.BASE_DIR).rglob('*.py')
            if 'tests' not in path.parts and pattern.search(path.read_text())
        }
        self.assertEqual(users, {'scanner/tools/runner.py'})
