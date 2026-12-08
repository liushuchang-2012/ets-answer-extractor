# -*- coding: utf-8 -*-
"""ets_web.py —— 本地网页服务（仅 127.0.0.1）

接口：
    GET  /api/papers              试卷清单
    GET  /api/paper?id=xxx        单套试卷（分节 + 原文 + 媒体）
    GET  /api/media?id=xxx&path=  试卷内的音频/图片（支持 Range，可拖动进度）
    GET  /api/current-dir         当前数据目录
    GET  /api/dirs?path=          目录浏览器
    POST /api/set-dir  {dir}      切换数据目录
    POST /api/reset-dir           恢复默认
    POST /api/open-dir            在资源管理器里打开当前数据目录
"""

import json
import os
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import ets_config
from ets_core import (content_dirs, load_paper, paper_mtime, summary_counts,
                     TYPE_META, type_rank, type_title)

BASE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.join(BASE, "ets-ui")
DEFAULT_PORT = 8890
MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".wav": "audio/wav",
    ".ogg": "audio/ogg",
    ".ico": "image/x-icon",
}

_lock = threading.Lock()
_state = {"root": "", "cache": {}, "cache_at": 0.0}
CACHE_TTL = 4.0


def log(msg):
    try:
        print(msg, flush=True)
    except Exception:
        pass


# ---------------------------------------------------------------- 数据

def set_root(path):
    with _lock:
        _state["root"] = path
        _state["cache"].clear()
        _state["cache_at"] = 0.0


def current_root():
    return _state["root"]


def list_papers():
    root = current_root()
    now = time.time()
    with _lock:
        if now - _state["cache_at"] < CACHE_TTL and _state["cache"].get("root") == root:
            return _state["cache"]["papers"]
    out = []
    if os.path.isdir(root):
        try:
            names = sorted(os.listdir(root))
        except OSError:
            names = []
        for n in names:
            p = os.path.join(root, n)
            if not os.path.isdir(p):
                continue
            dirs = content_dirs(p)
            if not dirs:
                continue
            counts = summary_counts(p)
            if not counts:
                continue
            out.append({
                "id": n,
                "dirs": len(dirs),
                "mtime": paper_mtime(p),
                "counts": counts,
            })
    out.sort(key=lambda r: r["mtime"], reverse=True)
    with _lock:
        _state["cache"] = {"root": root, "papers": out}
        _state["cache_at"] = now
    return out


def paper_dir(pid):
    """pid 必须在数据目录下的真实子目录里，防目录穿越。"""
    if not pid or os.sep in pid or "/" in pid or pid in (".", ".."):
        return None
    p = os.path.join(current_root(), pid)
    if not os.path.isdir(p):
        return None
    if not content_dirs(p):
        return None
    return p


def media_file(pid, rel):
    pd = paper_dir(pid)
    if not pd or not rel:
        return None
    target = os.path.realpath(os.path.join(pd, rel))
    base = os.path.realpath(pd) + os.sep
    if not target.startswith(base) or not os.path.isfile(target):
        return None
    return target


# ---------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    server_version = "ETSAnswers/2.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    # -- 小工具
    def _send(self, body, ctype, code=200, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send(body, "application/json; charset=utf-8", code)

    def fail(self, msg, code=400):
        self.send_json({"error": msg}, code)

    def read_body(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return {}
        if n <= 0 or n > 1 << 20:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8")) or {}
        except Exception:
            return {}

    # -- GET
    def do_GET(self):
        u = urlparse(self.path)
        path, q = u.path, parse_qs(u.query)

        if path == "/api/papers":
            papers = list_papers()
            self.send_json({
                "root": current_root(),
                "rootExists": os.path.isdir(current_root()),
                "papers": papers,
            })
            return

        if path == "/api/paper":
            pid = (q.get("id") or [""])[0]
            pd = paper_dir(pid)
            if not pd:
                self.fail("试卷不存在", 404)
                return
            try:
                data = load_paper(pd)
            except Exception as e:
                self.fail("解析失败：%s" % e, 500)
                return
            data["mtime"] = paper_mtime(pd)
            self.send_json(data)
            return

        if path == "/api/media":
            pid = (q.get("id") or [""])[0]
            rel = (q.get("path") or [""])[0]
            fp = media_file(pid, rel.replace("\\", "/"))
            if not fp:
                self.fail("文件不存在", 404)
                return
            self.serve_file(fp)
            return

        if path == "/api/current-dir":
            self.send_json({
                "root": current_root(),
                "default": ets_config.default_root(),
                "exists": os.path.isdir(current_root()),
                "env": bool(os.environ.get(ets_config.ENV_NAME, "").strip()),
            })
            return

        if path == "/api/dirs":
            p = (q.get("path") or [""])[0]
            self.send_json(ets_config.list_dirs(p))
            return

        if path == "/api/meta":
            self.send_json({
                "types": [{"key": k, "title": type_title(k), "rank": type_rank(k)}
                          for k in TYPE_META],
                "version": 2,
            })
            return

        # 静态资源
        if path == "/":
            path = "/index.html"
        self.serve_static(path)

    def do_HEAD(self):
        self.do_GET()

    def serve_static(self, path):
        rel = path.lstrip("/").replace("/", os.sep)
        fp = os.path.realpath(os.path.join(UI, rel))
        base = os.path.realpath(UI) + os.sep
        if not fp.startswith(base) or not os.path.isfile(fp):
            self.fail("404", 404)
            return
        try:
            with open(fp, "rb") as f:
                body = f.read()
        except OSError:
            self.fail("读取失败", 500)
            return
        ext = os.path.splitext(fp)[1].lower()
        self._send(body, MIME.get(ext, "application/octet-stream"))

    def serve_file(self, fp):
        """带 Range 支持，音频才能拖动进度条。"""
        try:
            size = os.path.getsize(fp)
        except OSError:
            self.fail("读取失败", 404)
            return
        ctype = MIME.get(os.path.splitext(fp)[1].lower(), "application/octet-stream")
        rng = self.headers.get("Range") or ""
        start, end = 0, size - 1
        partial = False
        if rng.startswith("bytes=") and size > 0:
            spec = rng[6:].split(",")[0].strip()
            a, _, b = spec.partition("-")
            try:
                if a:
                    start = int(a)
                    if b:
                        end = min(int(b), size - 1)
                elif b:
                    start = max(0, size - int(b))
                if 0 <= start <= end < size:
                    partial = True
                else:
                    start, end, partial = 0, size - 1, False
            except ValueError:
                start, end, partial = 0, size - 1, False

        length = end - start + 1
        self.send_response(206 if partial else 200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        if partial:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            with open(fp, "rb") as f:
                f.seek(start)
                left = length
                while left > 0:
                    chunk = f.read(min(65536, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    # -- POST
    def do_POST(self):
        path = urlparse(self.path).path

        if path == "/api/set-dir":
            d = (self.read_body().get("dir") or "").strip()
            if not d:
                self.fail("请输入目录路径")
                return
            try:
                root = ets_config.save_root(d)
            except Exception as e:
                self.fail(str(e))
                return
            set_root(root)
            self.send_json({"root": root, "papers": list_papers()})
            return

        if path == "/api/reset-dir":
            root = ets_config.reset_root()
            set_root(root)
            self.send_json({"root": root, "papers": list_papers(),
                            "exists": os.path.isdir(root)})
            return

        if path == "/api/open-dir":
            root = current_root()
            if not os.path.isdir(root):
                self.fail("目录不存在：" + root)
                return
            try:
                if sys.platform.startswith("win"):
                    os.startfile(root)  # noqa: S606
                elif sys.platform == "darwin":
                    os.system('open "%s"' % root.replace('"', ""))
                else:
                    os.system('xdg-open "%s" >/dev/null 2>&1 &' % root.replace('"', ""))
            except Exception as e:
                self.fail("打开失败：%s" % e, 500)
                return
            self.send_json({"ok": True, "root": root})
            return

        self.fail("404", 404)


class Server(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def port_alive(port):
    """端口上是否已经跑着本程序。"""
    import urllib.request
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/meta" % port, timeout=0.6) as r:
            data = json.loads(r.read().decode("utf-8"))
        return bool(data.get("version") == 2)
    except Exception:
        return False


def parse_args(argv):
    args = [a for a in argv[1:]]
    port = DEFAULT_PORT
    no_browser = False
    target = None
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("-p", "--port") and i + 1 < len(args):
            try:
                port = int(args[i + 1])
            except ValueError:
                pass
            i += 2
            continue
        if a in ("-n", "--no-browser"):
            no_browser = True
            i += 1
            continue
        if a.startswith("-"):
            i += 1
            continue
        if target is None:
            target = a
        i += 1
    return port, no_browser, target


def main():
    port, no_browser, target = parse_args(sys.argv)

    root = ets_config.load_root()
    if target:
        d = ets_config.expand(target)
        if os.path.isdir(d):
            try:
                root = ets_config.save_root(d)
            except Exception:
                root = d
        else:
            log("! 指定的目录不存在，沿用原目录：%s" % d)
    set_root(root)

    # 已有实例在跑：直接开浏览器，不重复起服务
    for p in (port, DEFAULT_PORT):
        if port_alive(p):
            log("已在运行：http://127.0.0.1:%d/" % p)
            if not no_browser:
                try:
                    webbrowser.open("http://127.0.0.1:%d/" % p)
                except Exception:
                    pass
            return

    srv = None
    for p in range(port, port + 20):
        try:
            srv = Server(("127.0.0.1", p), Handler)
            port = p
            break
        except OSError:
            continue
    if srv is None:
        log("! 8890~%d 都被占用，起不来" % (port + 19))
        return

    log("ETS 试卷答案查看器")
    log("  地址：http://127.0.0.1:%d/" % port)
    log("  数据：%s" % root)
    if not os.path.isdir(root):
        log("  ! 这个目录不存在，请在页面里点「更改目录」")
    log("  Ctrl+C 退出")

    if not no_browser:
        def _open():
            time.sleep(0.6)
            try:
                webbrowser.open("http://127.0.0.1:%d/" % port)
            except Exception:
                pass
        threading.Thread(target=_open, daemon=True).start()

    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
