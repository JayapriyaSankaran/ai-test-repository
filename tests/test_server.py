import os
import subprocess
import time
import requests
import signal

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
APP_DIR = os.path.join(BASE_DIR, '..', 'ai-dev-repository')
NODE_CMD = os.environ.get('NODE', 'node')


def wait_for_health(url, timeout=10.0):
    start = time.time()
    while time.time() - start < timeout:
        try:
            r = requests.get(url, timeout=1.0)
            if r.status_code == 200:
                return r
        except Exception:
            pass
        time.sleep(0.2)
    raise RuntimeError(f"Service did not become ready at {url} within {timeout}s")


import pytest


@pytest.fixture(scope='session')
def server_process():
    """Start the Node.js server from the ai-dev-repository and stop it after tests."""
    # repo layout: ../ai-test-repository/tests -> sibling ../ai-dev-repository
    cwd = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'ai-dev-repository'))
    # If package.json provides a start script, run node server.js directly to avoid npm shell complexity
    proc = subprocess.Popen([NODE_CMD, 'server.js'], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    try:
        health_url = 'http://localhost:3000/api/health'
        wait_for_health(health_url, timeout=12.0)
        yield
    finally:
        # Try to gracefully terminate
        try:
            proc.send_signal(signal.SIGINT)
        except Exception:
            pass
        try:
            proc.kill()
        except Exception:
            pass
        proc.wait(timeout=5)


def test_health_endpoint(server_process):
    r = requests.get('http://localhost:3000/api/health', timeout=3)
    assert r.status_code == 200
    json = r.json()
    assert 'status' in json
    assert json['status'] == 'Server is running'
    assert 'port' in json and int(json['port']) == 3000


def test_dashboard_page(server_process):
    r = requests.get('http://localhost:3000/', timeout=3)
    assert r.status_code == 200
    assert 'CSV Automation Dashboard' in r.text
    assert '<input type="file"' in r.text


def test_form_page(server_process):
    r = requests.get('http://localhost:3000/form', timeout=3)
    assert r.status_code == 200
    assert 'Random Number Generator' in r.text
    assert 'data-testid="input-id-number"' in r.text


def test_404_handler(server_process):
    r = requests.get('http://localhost:3000/this-route-does-not-exist', timeout=3)
    assert r.status_code == 404
    # The server responds with JSON for 404
    assert r.headers.get('content-type', '').startswith('application/json')
    js = r.json()
    assert 'error' in js and js['error'] == 'Endpoint not found'
