"""Local report service and durable per-posting dismissals."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import socket
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qsl, urlencode, urlunsplit


def url_key(url):
    parts = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith('utm_')]
    return digest(urlunsplit((parts.scheme.lower(), parts.netloc.lower(),
                              parts.path.rstrip('/'), urlencode(sorted(query)), '')))


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def database(directory):
    return sqlite3.connect(str(Path(directory) / 'dismissals.sqlite3'), timeout=10)


def deleted(directory):
    if not (Path(directory) / 'dismissals.sqlite3').exists():
        return set()
    with closing(database(directory)) as db:
        db.execute('CREATE TABLE IF NOT EXISTS dismissed (key TEXT PRIMARY KEY)')
        return {row[0] for row in db.execute('SELECT key FROM dismissed')}


def settings(directory):
    Path(directory).mkdir(exist_ok=True, parents=True)
    with closing(database(directory)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS dismissed (key TEXT PRIMARY KEY)')
        db.execute('CREATE TABLE IF NOT EXISTS service (id INTEGER PRIMARY KEY, port INTEGER, token TEXT)')
        row = db.execute('SELECT port, token FROM service WHERE id=1').fetchone()
        if row is None:
            with socket.socket() as sock:
                sock.bind(('127.0.0.1', 0))
                port = sock.getsockname()[1]
            db.execute('INSERT OR IGNORE INTO service VALUES (1,?,?)', (port, secrets.token_urlsafe(32)))
            row = db.execute('SELECT port, token FROM service WHERE id=1').fetchone()
        return row


def sync_hosted(directory):
    """Merge local dismissals into the private hosted watcher's list."""
    config = Path(directory) / 'hosted.json'
    if not config.exists():
        return
    host = json.loads(config.read_text())
    keys = deleted(directory)
    if not keys:
        return
    command = [host['gh'], 'api', f"repos/{host['repository']}/contents/dismissed.json"]
    current = json.loads(subprocess.check_output(command, timeout=20))
    remote = set(json.loads(base64.b64decode(current['content'])))
    if keys <= remote:
        return
    content = base64.b64encode(json.dumps(sorted(remote | keys)).encode()).decode()
    subprocess.run(command + ['-X', 'PUT', '--input', '-'], input=json.dumps({
        'message': 'Sync dismissed postings', 'content': content, 'sha': current['sha']
    }), text=True, stdout=subprocess.DEVNULL, check=True, timeout=20)


def start(directory):
    port, token = settings(directory)
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=1):
            pass
    except OSError:
        subprocess.Popen([sys.executable, os.path.abspath(__file__), directory],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
        for _ in range(40):
            try:
                with socket.create_connection(('127.0.0.1', port), timeout=.2):
                    break
            except OSError:
                time.sleep(.05)
    return port, token


def serve(directory):
    port, token = settings(directory)
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, data=b'', content='application/json'):
            self.send_response(status)
            self.send_header('Content-Type', content)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('X-Frame-Options', 'DENY')
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.headers.get('Host') != f'127.0.0.1:{port}':
                return self.reply(403)
            if self.path == '/dismissed' and secrets.compare_digest(self.headers.get('X-Job-Alert',''), token):
                return self.reply(200, json.dumps(sorted(deleted(directory))).encode())
            # Allow only the generated reports, never config, logs or database files.
            if self.path not in ('/results.html', '/alerts.html', '/jiohotstar.html'):
                return self.reply(404)
            try:
                data = (Path(directory) / self.path[1:]).read_bytes()
            except FileNotFoundError:
                return self.reply(404)
            self.reply(200, data, 'text/html; charset=utf-8')

        def do_POST(self):
            if (self.path != '/dismissed' or self.headers.get('Host') != f'127.0.0.1:{port}'
                    or self.headers.get('Origin') != f'http://127.0.0.1:{port}'
                    or not secrets.compare_digest(self.headers.get('X-Job-Alert',''), token)):
                return self.reply(403)
            try:
                size = int(self.headers.get('Content-Length', '0'))
                if not 0 < size <= 65536:
                    return self.reply(400)
                keys = json.loads(self.rfile.read(size))
                if not isinstance(keys, list) or not keys or not all(
                        isinstance(k, str) and re.fullmatch('[0-9a-f]{64}', k) for k in keys):
                    return self.reply(400)
            except (ValueError, UnicodeError):
                return self.reply(400)
            with closing(database(directory)) as db, db:
                db.executemany('INSERT OR IGNORE INTO dismissed VALUES (?)', [(k,) for k in keys])
            self.reply(204)
            sync_hosted(directory)

    ThreadingHTTPServer(('127.0.0.1', port), Handler).serve_forever()


if __name__ == '__main__':
    serve(sys.argv[1])
