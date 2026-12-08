# -*- coding: utf-8 -*-
"""数据目录的识别与持久化。

优先级：命令行参数（ets_web.py 处理） > 环境变量 ETS_ROOT > 配置文件 > 自动识别。
"""

import json
import os
import sys
import string
from pathlib import Path

CONFIG_NAME = "ets-config.json"
ENV_NAME = "ETS_ROOT"


def project_dir():
    return os.path.dirname(os.path.abspath(__file__))


def config_path():
    return os.path.join(project_dir(), CONFIG_NAME)


def default_root():
    home = Path.home()
    if sys.platform.startswith("win"):
        return str(home / "AppData" / "Roaming" / "ETS")
    return str(home / "ETS")


def expand(d):
    """吃掉用户粘贴时常带的引号、空白、尾部反斜杠与 %VAR% / ~。"""
    if not d:
        return ""
    s = str(d).strip()
    while len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        s = s[1:-1].strip()
    s = os.path.expandvars(os.path.expanduser(s))
    s = s.replace("/", os.sep).replace("\\\\", os.sep)
    if len(s) > 3 and s.endswith(os.sep):
        s = s[:-1]
    return s


def is_ets_root(d):
    """目录里至少有一个「内含 content_* 子目录」的子文件夹，才认作 ETS 数据目录。"""
    try:
        with os.scandir(d) as it:
            for e in it:
                if not e.is_dir():
                    continue
                try:
                    with os.scandir(e.path) as sub:
                        for s in sub:
                            if s.is_dir() and s.name.startswith("content_"):
                                return True
                except OSError:
                    continue
    except OSError:
        return False
    return False


def is_paper_dir(d):
    try:
        with os.scandir(d) as it:
            for e in it:
                if e.is_dir() and e.name.startswith("content_"):
                    return True
    except OSError:
        return False
    return False


def from_config():
    cp = config_path()
    if not os.path.isfile(cp):
        return None
    try:
        with open(cp, encoding="utf-8-sig") as f:
            data = json.load(f)
        d = expand(data.get("root", ""))
        if d and os.path.isdir(d):
            return os.path.abspath(d)
    except Exception:
        pass
    # 配置损坏或目录已失效：清掉，回退自动识别
    try:
        os.remove(cp)
    except OSError:
        pass
    return None


def load_root():
    env = expand(os.environ.get(ENV_NAME, ""))
    if env and os.path.isdir(env):
        return os.path.abspath(env)
    d = from_config()
    if d:
        return d
    return default_root()


def save_root(d):
    d = expand(d)
    if not d:
        raise ValueError("目录为空")
    if not os.path.isdir(d):
        raise ValueError("目录不存在：" + d)
    with open(config_path(), "w", encoding="utf-8") as f:
        json.dump({"root": d}, f, ensure_ascii=False, indent=2)
    return d


def reset_root():
    cp = config_path()
    if os.path.isfile(cp):
        try:
            os.remove(cp)
        except OSError:
            pass
    return default_root()


def drives():
    """Windows 下可用的盘符列表；其它平台返回根目录。"""
    if sys.platform.startswith("win"):
        return [c + ":\\" for c in string.ascii_uppercase if os.path.isdir(c + ":\\")]
    return ["/"]


def list_dirs(path):
    """给前端的目录浏览器用：返回当前目录、上级目录、子目录列表。"""
    p = expand(path)
    if not p or not os.path.isdir(p):
        p = ""
    if not p:
        return {
            "path": "",
            "parent": None,
            "isRoot": False,
            "dirs": [{"name": d, "hasContent": False, "isRoot": is_ets_root(d)} for d in drives()],
        }
    parent = None
    up = os.path.dirname(p.rstrip(os.sep))
    if up and up != p:
        parent = up
    out = []
    try:
        with os.scandir(p) as it:
            for e in it:
                if not e.is_dir():
                    continue
                if e.name.startswith(".") or e.name in ("$RECYCLE.BIN", "System Volume Information"):
                    continue
                out.append({
                    "name": e.name,
                    "hasContent": is_paper_dir(e.path),
                    "isRoot": is_ets_root(e.path),
                })
    except OSError:
        pass
    # 数据目录、试卷目录排前面，其余（缓存/哈希垃圾目录）按名字跟在后面
    out.sort(key=lambda r: (0 if r["isRoot"] else 1, 0 if r["hasContent"] else 1,
                            r["name"].lower()))
    return {"path": p, "parent": parent, "isRoot": is_ets_root(p), "dirs": out}
