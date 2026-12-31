"""A program that behaves well or badly on request. It stands in for the real tools."""

import json
import os
import signal
import subprocess
import sys
import time


def out(text):
    sys.stdout.write(text)
    sys.stdout.flush()


def host(number):
    out(json.dumps({'host': f'192.0.2.{number}', 'port': 80}) + '\n')


mode = sys.argv[1]
if mode == 'echo':
    for line in sys.stdin:
        out(json.dumps({'host': line.strip(), 'port': 1}) + '\n')
elif mode == 'environment':
    out(json.dumps({'host': json.dumps([dict(os.environ), os.getcwd(), sys.argv[2:]]), 'port': 1}) + '\n')
elif mode == 'hang':
    host(1)
    time.sleep(60)
elif mode == 'stubborn':
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    host(1)
    time.sleep(60)
elif mode == 'crash':
    host(1)
    sys.stderr.write('x' * 100_000 + 'password hunter2')
    sys.exit(3)
elif mode == 'endless':
    while True:
        host(1)
elif mode == 'endless-line':
    while True:
        out('x' * 10_000)
elif mode == 'endless-errors':
    while True:
        sys.stderr.write('x' * 10_000)
elif mode == 'mixed':
    host(1)
    out('not json\n[]\n{"host": "a"}\n{"host": "a", "port": true}\n\n' + '[' * 100_000 + '\n')
    out('x' * 300_000 + '\n')
    sys.stdout.buffer.write(b'\xff\xfe\n')
    sys.stdout.buffer.flush()
    host(2)
    out('{"host": "last line without an end", "port": 3}')
elif mode in ('children', 'parent-waits'):
    # The child keeps the output open after the parent has gone.
    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
    out(json.dumps({'host': 'child', 'port': child.pid}) + '\n')
    if mode == 'parent-waits':
        time.sleep(60)
elif mode == 'memory':
    time.sleep(0.3)  # until the limit is set
    kept = bytearray(300 * 1024 * 1024)
    out(json.dumps({'host': 'too much memory', 'port': len(kept)}) + '\n')
elif mode == 'file':
    time.sleep(0.3)
    signal.signal(signal.SIGXFSZ, signal.SIG_DFL)
    with open('large', 'wb') as file:
        file.write(b'x' * 5_000_000)
    host(1)
