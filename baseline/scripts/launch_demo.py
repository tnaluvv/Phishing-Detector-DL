"""Open the local Windows demo and keep its servers alive until Enter or Ctrl+C."""

import json
import shutil
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / 'frontend'
HOME = 'http://127.0.0.1:5173'
API = 'http://127.0.0.1:8000'
LOCAL_HTTP = build_opener(ProxyHandler({}))


def port_in_use(port):
    with socket.socket() as connection:
        connection.settimeout(0.5)
        return connection.connect_ex(('127.0.0.1', port)) == 0


def read_local(url):
    with LOCAL_HTTP.open(url, timeout=1) as response:
        return response.read(65536)


def wait_until_ready(children):
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        for name, process in children.items():
            if process.poll() is not None:
                raise RuntimeError(f'{name} stopped during startup. Check the messages above.')
        try:
            if json.loads(read_local(API + '/api/v1/health')).get('model_ready') is False:
                raise RuntimeError('The API could not load the model. Check the model path in README.md.')
            if (b'<title>Phishing Website Detector</title>' in read_local(HOME)
                    and json.loads(read_local(HOME + '/api/v1/health')).get('model_ready') is True):
                return
        except (URLError, OSError, ValueError, AttributeError):
            pass  # A server can listen before it is ready to answer.
        time.sleep(0.3)
    raise RuntimeError('Demo startup timed out. Check the services on local ports 8000 and 5173.')


def main():
    children = {}
    try:
        print('Starting Phishing Website Detector...', flush=True)
        if not port_in_use(8000):
            children['API'] = subprocess.Popen([
                sys.executable, '-m', 'uvicorn', 'phishing_detector.api:app',
                '--host', '127.0.0.1', '--port', '8000',
            ], cwd=ROOT, stdin=subprocess.DEVNULL)
        if not port_in_use(5173):
            node = shutil.which('node')
            vite = FRONTEND / 'node_modules' / 'vite' / 'bin' / 'vite.js'
            if not node or not vite.is_file():
                raise RuntimeError('Install Node.js and run npm.cmd ci in the frontend folder. See README.md.')
            children['Frontend'] = subprocess.Popen([node, vite], cwd=FRONTEND, stdin=subprocess.DEVNULL)

        wait_until_ready(children)
        print(f'Detector ready: {HOME}', flush=True)
        webbrowser.open(HOME)
        if children:
            input('Keep this window open during the demo. Press Enter here to stop.\n')
    except KeyboardInterrupt:
        pass
    except (RuntimeError, OSError, EOFError) as error:
        print(f'Launcher error: {error}', file=sys.stderr)
        return 1
    finally:
        for process in reversed(children.values()):
            if process.poll() is None:
                # The Windows venv launcher and Vite can both have child processes.
                subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                process.wait(timeout=10)
    return 0


if __name__ == '__main__':
    sys.exit(main())
