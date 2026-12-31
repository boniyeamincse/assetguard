"""Starts a tool, reads its results and makes sure that nothing of it stays behind.

Tools handle data from hostile hosts, so a tool is not trusted: it gets no secrets, and its time, memory and output
are limited.
"""

import contextlib
import logging
import os
import pwd
import selectors
import shutil
import signal
import subprocess
import tempfile
import time
from pathlib import Path

from django.conf import settings

from .adapter import Limits
from .versions import tool_path

logger = logging.getLogger(__name__)

CHUNK = 64 * 1024
STDERR_KEPT = 4 * 1024
POLL = 0.2  # seconds
PREFIX = 'assetguard-'
GRACE = 2  # seconds between asking a tool to stop and killing it
# Both replace themselves with the next program, so the process number stays the same.
SETPRIV, PRLIMIT = '/usr/bin/setpriv', '/usr/bin/prlimit'
COULD_NOT_START = (126, 127)  # their exit codes when they cannot run the next program


class ToolFailed(Exception):
    """The results are incomplete. The text is shown to users."""


class ToolRun:
    """One run of a tool. Loop over it to get the observations while the tool works.

    Raises ToolFailed after the last observation if the tool did not finish properly. Leaving the loop early stops
    the tool. ``tick`` is called several times each second; an exception from it stops the tool too. ``bad_lines``
    counts the lines that were not understood.
    """

    def __init__(self, adapter, inputs, limits=None, *, tick=None, program=None):
        self.adapter = adapter
        self.inputs = inputs
        self.limits = limits or Limits()
        self.tick = tick or (lambda: None)
        self.program = program
        self.bad_lines = 0
        self.stderr = b''

    def __iter__(self):
        command = self._command()
        with tempfile.TemporaryDirectory(prefix=f'{PREFIX}{os.getpid()}-', ignore_cleanup_errors=True) as folder:
            targets, home = Path(folder, 'targets.txt'), Path(folder, 'home')
            home.mkdir()
            if settings.SCANNER_TOOLS_USER:
                os.chmod(folder, 0o711)  # noqa: S103 - the tool may pass through, but not look around
                os.chmod(home, 0o777)  # noqa: S103 - the one place where the tool may write
            targets.write_text(''.join(f'{target}\n' for target in self.inputs.targets), encoding='utf-8')
            with targets.open('rb') as stdin, self._start(command, home, stdin) as process:
                try:
                    for line in self._lines(process):
                        yield from self._observations(line)
                finally:
                    _stop(process)
                    _empty(home)
        if self.bad_lines:
            logger.warning('%s: %s lines were not understood', self.adapter.name, self.bad_lines)
        self._check_result(process.returncode)

    def _command(self):
        for target in self.inputs.targets:
            if not target or not target.isprintable() or any(character.isspace() for character in target):
                raise ValueError('A target must be one word, or it could be read as several.')
        arguments = self.adapter.build_command(self.inputs, self.limits)
        if set(arguments) & set(self.inputs.targets):
            raise ValueError('A target must not be an argument, where it could be read as an option.')
        program = Path(self.program or tool_path(self.adapter.name))
        if not program.is_file():
            raise ToolFailed(f'The tool {self.adapter.name} is not installed.')
        return [*_as_tool_user(), *self._limited(), str(program), *arguments]

    def _start(self, command, folder, stdin):
        # Nothing of the worker's environment, which holds the database password. No `preexec_fn`: the worker has
        # threads, and it could hang there.
        try:
            return subprocess.Popen(  # noqa: S603 - a fixed program and a list of arguments, without a shell
                command,
                stdin=stdin,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=folder,
                env={'HOME': folder, 'TMPDIR': folder},
                start_new_session=True,  # its own process group, to stop its children too
                bufsize=0,
            )
        except OSError as error:
            logger.warning('%s could not start: %s', self.adapter.name, error)
            raise ToolFailed(f'The tool {self.adapter.name} could not start.') from error

    def _limited(self):
        # Not --as: Go programs reserve far more address space than they use.
        data, files = self.limits.memory_bytes, self.limits.file_bytes
        return [PRLIMIT, f'--data={data}', f'--fsize={files}', '--core=0', '--']

    def _lines(self, process):
        """Complete lines of standard output, until the tool ends."""
        splitter = _Splitter(self.limits.line_bytes)
        deadline = time.monotonic() + self.limits.seconds
        size, ended = 0, False
        with selectors.DefaultSelector() as selector:
            for stream in (process.stdout, process.stderr):
                selector.register(stream, selectors.EVENT_READ)
            while True:
                if time.monotonic() > deadline:
                    raise ToolFailed(f'{self.adapter.name} did not finish within {self.limits.seconds:g} seconds.')
                self.tick()
                ready = selector.select(POLL)
                for key, _ in ready:
                    data = os.read(key.fd, CHUNK)
                    size += len(data)
                    if not data:
                        selector.unregister(key.fileobj)
                    elif key.fileobj is process.stderr:
                        self.stderr = (self.stderr + data)[-STDERR_KEPT:]
                    else:
                        yield from splitter.add(data)
                if size > self.limits.output_bytes:
                    raise ToolFailed(f'{self.adapter.name} wrote more than the permitted amount of output.')
                if ended and not ready:
                    break
                if not ended and _has_ended(process):
                    ended = True
                    _signal(process, signal.SIGKILL)  # children may hold the output open; then read what is left
        yield from splitter.rest()
        self.bad_lines += splitter.too_long

    def _observations(self, line):
        try:
            text = line.decode('utf-8').strip()
            found = self.adapter.parse_line(text) if text else None
        except ValueError:  # also invalid UTF-8 and JSON
            self.bad_lines += 1
            return
        if found is not None:
            yield found

    def _check_result(self, exit_code):
        stderr = self.stderr.decode('utf-8', 'replace')
        if exit_code in COULD_NOT_START:
            logger.warning('%s could not start: %s', self.adapter.name, ascii(stderr))
            raise ToolFailed(f'The tool {self.adapter.name} could not start.')
        if not self.adapter.is_success(exit_code, stderr):
            logger.warning('%s ended with code %s: %s', self.adapter.name, exit_code, ascii(stderr))
            raise ToolFailed(f'{self.adapter.name} stopped with an error (code {exit_code}).')


class _Splitter:
    """Splits data into lines without keeping more than one line in memory. Drops lines that are too long."""

    def __init__(self, limit):
        self.limit = limit
        self.buffer = b''
        self.dropping = False
        self.too_long = 0

    def add(self, data):
        *lines, self.buffer = (self.buffer + data).split(b'\n')
        for line in lines:
            if self.dropping:
                self.dropping = False  # this is the end of the long line
            elif len(line) > self.limit:
                self.too_long += 1
            else:
                yield line
        if self.dropping or len(self.buffer) > self.limit:
            self.too_long += not self.dropping
            self.dropping, self.buffer = True, b''

    def rest(self):
        if self.buffer and not self.dropping:
            yield self.buffer


def _as_tool_user():
    """Start as another user, who cannot read the files and settings of AssetGuard or send signals to it."""
    user = settings.SCANNER_TOOLS_USER
    if not user:
        return []
    identity = [f'--reuid={user}', f'--regid={user}', '--clear-groups', '--no-new-privs']
    nothing = ['--inh-caps=-all', '--ambient-caps=-all']
    return [SETPRIV, *identity, *nothing, '--pdeathsig=KILL', '--']


def _empty(home):
    """The worker may not delete the files of the tool user, so that user does it."""
    if prefix := _as_tool_user():
        command = [*prefix, '/usr/bin/find', str(home), '-mindepth', '1', '-delete']
        subprocess.run(command, env={}, capture_output=True, timeout=60, check=False)  # noqa: S603 - fixed command


def remove_leftovers():
    """Delete the private folders of workers that were killed."""
    for folder in Path(tempfile.gettempdir()).glob(f'{PREFIX}[0-9]*-*'):
        worker = folder.name.removeprefix(PREFIX).split('-')[0]
        if worker.isdecimal() and not Path('/proc', worker).exists() and folder.owner() == _own_name():
            _empty(folder / 'home')
            shutil.rmtree(folder, ignore_errors=True)


def _own_name():
    return pwd.getpwuid(os.geteuid()).pw_name


def _has_ended(process):
    # Without collecting the result: until then nothing else can get the same process number.
    return os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None


def _signal(process, number):
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, number)


def _stop(process):
    """End the whole process group, first politely."""
    if process.returncode is None:
        if not _has_ended(process):
            _signal(process, signal.SIGTERM)
            deadline = time.monotonic() + GRACE
            while not _has_ended(process) and time.monotonic() < deadline:
                time.sleep(0.05)
        _signal(process, signal.SIGKILL)
        process.wait()
        _wait_for_children(process.pid)


def _wait_for_children(group):
    """Killed processes need a moment to end. Until then they could still send something."""
    deadline = time.monotonic() + GRACE
    while time.monotonic() < deadline:
        try:
            os.killpg(group, 0)  # sends nothing; fails when the group is empty
        except ProcessLookupError:
            return
        time.sleep(0.005)
