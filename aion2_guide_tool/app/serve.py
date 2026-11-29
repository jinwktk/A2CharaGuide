# -*- coding: utf-8 -*-
# 手元のPCでガイドを開くための小さなサーバー。ページの「今すぐ更新」「更新」から、公式データの取得と作り直しを直接行う。
# 127.0.0.1 だけで待ち受け、外からは見えない。標準ライブラリのみ。
import json, os, re, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

APP = os.path.dirname(os.path.abspath(__file__))
HTML = os.path.join(os.path.dirname(APP), 'aion2_build_guide.html')
HOST = '127.0.0.1'
PORT = 8765
HOSTS = {f'{HOST}:{PORT}', f'localhost:{PORT}'}
def char_keys() -> list:
    """builds.py に書かれているキャラのキー（k='nyr' など）。重い読み込みを避けて文字列から拾う。"""
    with open(os.path.join(APP, 'builds.py'), encoding='utf-8') as f:
        return re.findall(r"dict\(k='([a-z0-9_]+)'", f.read())


def steps(k: str) -> tuple:
    return (('公式データを取得しています', ['fetch.py'] + ([k] if k else [])), ('ガイドを作り直しています', ['planner.py', HTML]))

LOCK = threading.Lock()
STATE = {'state': 'idle', 'step': '', 'line': '', 'started': 0.0, 'ended': 0.0, 'error': '', 'k': ''}


def snapshot() -> dict:
    with LOCK:
        return dict(STATE)


def put(**kw) -> None:
    with LOCK:
        STATE.update(kw)


def run_update(k: str) -> None:
    """取得（k があればそのキャラだけ）→ 作り直し。途中経過（各スクリプトの最後の出力行）を STATE に入れる。"""
    try:
        for label, args in steps(k):
            put(step=label, line='')
            p = subprocess.Popen([sys.executable, '-I', '-X', 'utf8'] + args, cwd=APP, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 text=True, encoding='utf-8', errors='replace')
            last = ''
            for line in p.stdout:
                if line.strip():
                    last = line.strip()[:200]
                    put(line=last)
            if p.wait() != 0:
                put(state='error', error=f'{label}の途中で失敗しました: {last}', ended=time.time())
                return
        put(state='done', step='完了', ended=time.time())
    except Exception as e:  # 起動できない等。ページに理由を出す
        put(state='error', error=f'更新を実行できませんでした: {e}', ended=time.time())


def start_update(k: str) -> bool:
    with LOCK:
        if STATE['state'] == 'running':
            return False
        STATE.update(state='running', step='開始しています', line='', error='', started=time.time(), ended=0.0, k=k)
    threading.Thread(target=run_update, args=(k,), daemon=True).start()
    return True


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        pass

    def send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, code: int, obj: dict) -> None:
        self.send(code, json.dumps(obj, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8')

    def host_ok(self) -> bool:
        return self.headers.get('Host', '') in HOSTS

    def do_GET(self) -> None:
        if not self.host_ok():
            self.send_json(403, {'error': 'forbidden'})
            return
        path = self.path.split('?')[0]
        if path in ('/', '/index.html'):
            try:
                with open(HTML, 'rb') as f:
                    self.send(200, f.read(), 'text/html; charset=utf-8')
            except OSError:
                self.send(404, 'ガイドのHTMLがまだありません。ページの更新ボタンか 更新.bat で作ってください。'.encode('utf-8'), 'text/plain; charset=utf-8')
        elif path == '/api/status':
            self.send_json(200, snapshot())
        else:
            self.send_json(404, {'error': 'not found'})

    def do_POST(self) -> None:
        # 他のサイトから勝手に呼ばれないよう、Host・独自ヘッダー・Origin を確認する（独自ヘッダーは他サイトからは付けられない）
        origin = self.headers.get('Origin')
        if not self.host_ok() or self.headers.get('X-A2Guide') != '1' or (origin and origin.split('//')[-1] not in HOSTS):
            self.send_json(403, {'error': 'forbidden'})
            return
        if self.path.split('?')[0] != '/api/update':
            self.send_json(404, {'error': 'not found'})
            return
        k = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get('k') or [''])[0]
        if k and k not in char_keys():
            self.send_json(400, {'error': 'unknown character'})
            return
        started = start_update(k)
        self.send_json(202 if started else 409, {'started': started, **snapshot()})


def already_running() -> bool:
    try:
        with urllib.request.urlopen(f'http://{HOST}:{PORT}/api/status', timeout=2) as r:
            return 'state' in json.loads(r.read().decode('utf-8'))
    except (urllib.error.URLError, OSError, ValueError):
        return False


def main() -> None:
    sys.stdout.reconfigure(encoding='utf-8')
    url = f'http://{HOST}:{PORT}/'
    if already_running():
        print('すでに起動しています。ブラウザで開きます:', url)
        webbrowser.open(url)
        return
    try:
        srv = ThreadingHTTPServer((HOST, PORT), Handler)
    except OSError as e:
        print(f'ポート {PORT} を使えませんでした（ほかのアプリが使用中の可能性）: {e}')
        sys.exit(1)
    print('ガイドを開きます:', url)
    print('この窓を閉じると、ページからの更新ができなくなります（ガイド自体は閉じるまで見られます）。')
    if '--no-open' not in sys.argv:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
