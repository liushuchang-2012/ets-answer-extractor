# -*- coding: utf-8 -*-
"""解析与渲染核心：把一套试卷目录解析成结构化小节，CLI 与网页共用。

数据形态（实测 ETS 客户端）：
    <数据目录>/<试卷ID>/content_<stid>/content.json   原始稿，题干常为 ets_th1 占位符
    <数据目录>/<试卷ID>/content_<stid>/content2.json  处理后，题干带真实题号 "5. What ..."
    <数据目录>/<试卷ID>/content_<stid>/material/*.mp3|jpg  音频与图片

各 collector 的答案位置：
    choose   info.xtlist[]  → answer 是字母，xxlist 里 xx_mc 对得上的那条是答案内容
    role     info.question[] → std[] 是由短到长的多档参考答案（"role":"b" 表示难度档）
    picture  info.keypoint（要点）+ std[]（由短到长的转述范文）
    read     info.value（朗读短文原文）
    word     info.value（短文）+ info.translate（逐段中英对照）
"""

import json
import os
import re

BR = re.compile(r"\s*<\s*/?\s*br\s*/?\s*>\s*", re.I)
P_TAG = re.compile(r"<\s*/?\s*p\b[^>]*>", re.I)
TAG = re.compile(r"<[^>]*>")
ETS_TH = re.compile(r"\bets_th\d+\b\s*", re.I)
LEAD_NUM = re.compile(r"^\s*(\d{1,3})\s*[.、．:：]\s*")
MANY_NL = re.compile(r"\n{3,}")


def html_to_text(s):
    """HTML 片段 → 干净文本：</p> 变空行，<br> 变换行，去标签、解实体。"""
    if not s:
        return ""
    s = str(s)
    s = BR.sub("\n", s)
    s = P_TAG.sub("\n\n", s)
    s = TAG.sub("", s)
    # 先解实体再去标签会漏掉被转义的标签，这里顺序反过来更稳
    import html as _html
    s = _html.unescape(s)
    lines = [ln.strip() for ln in s.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    s = "\n".join(lines)
    s = MANY_NL.sub("\n\n", s)
    return s.strip()


def gv(o):
    """兼容 {"value": x} 与裸字符串两种写法。"""
    if o is None:
        return ""
    if isinstance(o, str):
        return o
    if isinstance(o, dict):
        return o.get("value") or ""
    return ""


def split_num(text):
    """把 "5. What can we learn?" 拆成 ("5", "What can we learn?")；无题号则 ("", 原文)。"""
    t = ETS_TH.sub("", html_to_text(text)).strip()
    m = LEAD_NUM.match(t)
    if m:
        return m.group(1), t[m.end():].strip()
    return "", t


def _variants(std):
    """std[] → 去重后的候选答案，按「由短到长」排序。"""
    out, seen = [], set()
    for it in std or []:
        v = html_to_text(gv(it)).strip()
        if v and v not in seen:
            seen.add(v)
            out.append(v)
    out.sort(key=len)
    return out


def _points(text):
    """要点文本 → 条目列表，识别 "1. xxx" 编号。"""
    out = []
    for ln in html_to_text(text).split("\n"):
        ln = ln.strip()
        if not ln:
            continue
        m = LEAD_NUM.match(ln)
        out.append((m.group(1), ln[m.end():].strip()) if m else ("", ln))
    return out


def collect_choose(info):
    items = []
    for xt in info.get("xtlist") or []:
        n, q = split_num(xt.get("xt_nr"))
        ans = (xt.get("answer") or "").strip().upper()
        opts = []
        for xx in xt.get("xxlist") or []:
            mc = (xx.get("xx_mc") or "").strip().upper()
            body = html_to_text(xx.get("xx_nr")).strip()
            if mc:
                opts.append({"k": mc, "t": body, "ok": bool(ans) and mc == ans})
        hit = next((o for o in opts if o["ok"]), None)
        items.append({
            "n": n or (xt.get("xt_xh") or ""),
            "q": q,
            "a": ans,
            "at": hit["t"] if hit else "",
            "opts": opts,
            "note": html_to_text(xt.get("xt_analy") or xt.get("xt_value")).strip(),
        })
    return items


def collect_role(info):
    items = []
    for q in info.get("question") or []:
        n, qtext = split_num(q.get("ask"))
        vs = _variants(q.get("std"))
        if not vs:
            continue
        items.append({
            "n": n or (q.get("xh") or ""),
            "q": qtext,
            "a": vs[0],
            "full": vs[-1] if len(vs) > 1 else "",
            "alts": vs,
            "kw": html_to_text(q.get("keywords")).strip(),
        })
    return items


def collect_picture(info):
    pts = _points(info.get("keypoint"))
    vs = _variants(info.get("std"))
    if not vs:
        vs = _variants([info.get("value")])
    if not pts and not vs:
        return []
    return [{
        "points": pts,
        "a": vs[-1] if vs else "",
        "alts": vs,
        "script": html_to_text(info.get("value")).strip(),
    }]


def collect_read(info):
    v = html_to_text(info.get("value"))
    return [{"a": v}] if v else []


def collect_word(info):
    v = html_to_text(info.get("value"))
    if not v:
        return []
    return [{"a": v, "tr": html_to_text(info.get("translate")).strip(),
             "title": html_to_text(info.get("read_title")).strip()}]


COLLECTORS = {
    "choose": collect_choose,
    "role": collect_role,
    "picture": collect_picture,
    "read": collect_read,
    "word": collect_word,
}

# 展示顺序与标题；数字用于排序，未知类型排到最后按名字排
TYPE_META = {
    "choose": ("听后选择", 10),
    "role": ("听后回答", 20),
    "picture": ("听后转述", 30),
    "read": ("朗读短文", 40),
    "word": ("词汇短文", 50),
    "repeat_essay": ("背诵短文", 60),
    "repeat_dialogue": ("背诵对话", 70),
}


def type_title(key):
    return TYPE_META.get(key, (key, 900))[0]


def type_rank(key):
    return TYPE_META.get(key, (key, 900))[1]


# ---------------------------------------------------------------- 纯文本渲染

def section_lines(key, items, with_options=False):
    """一个小节 → 文本行。"""
    out = []
    if key == "choose":
        for i, it in enumerate(items, 1):
            num = it.get("n") or str(i)
            if it.get("q"):
                out.append("%s. %s" % (num, it["q"]))
            ans = "%s  %s" % (it.get("a") or "?", it.get("at") or "")
            out.append(ans.rstrip())
            if with_options:
                for o in it.get("opts") or []:
                    out.append("   %s%s %s" % ("*" if o["ok"] else " ", o["k"], o["t"]))
            out.append("")
        return out

    if key == "role":
        for i, it in enumerate(items, 1):
            num = it.get("n") or str(i)
            if it.get("q"):
                out.append("%s. %s" % (num, it["q"]))
            out.append("   简答：%s" % it.get("a", ""))
            if it.get("full") and it["full"] != it.get("a"):
                out.append("   完整：%s" % it["full"])
            if it.get("kw"):
                out.append("   关键词：%s" % it["kw"])
            out.append("")
        return out

    if key == "picture":
        for it in items:
            if it.get("points"):
                out.append("要点：")
                for i, (n, t) in enumerate(it["points"], 1):
                    out.append("  %s. %s" % (n or i, t))
                out.append("")
            if it.get("a"):
                out.append("参考转述：")
                out.append(it["a"])
                out.append("")
        return out

    for it in items:
        if it.get("title"):
            out.append(it["title"])
        if it.get("a"):
            out.append(it["a"])
        if it.get("tr"):
            out.append("")
            out.append("中英对照：")
            out.append(it["tr"])
        out.append("")
    return out


def section_text(key, items, with_options=False):
    lines = section_lines(key, items, with_options)
    while lines and not lines[-1].strip():
        lines.pop()
    body = "\n".join(lines)
    return body if body else "（本套无此题型内容）"


def render_text(sections, title=None, with_options=False):
    """整卷 → 可复制的纯文本。"""
    parts = []
    if title:
        parts.append(title)
        parts.append("=" * max(12, len(title) * 2))
        parts.append("")
    for s in sections:
        parts.append("【%s】" % s["title"])
        parts.append(section_text(s["key"], s["items"], with_options))
        parts.append("")
    return "\n".join(parts).rstrip() + "\n"


# ---------------------------------------------------------------- 目录 → 试卷

def _read_json(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return None


def _content_files(content_dir):
    """优先 content2.json（带真实题号），退回 content.json。"""
    for name in ("content2.json", "content.json"):
        p = os.path.join(content_dir, name)
        if os.path.isfile(p):
            data = _read_json(p)
            if isinstance(data, dict) and data.get("structure_type"):
                return data
    # 两个都坏时再试另一个
    for name in ("content.json", "content2.json"):
        p = os.path.join(content_dir, name)
        if os.path.isfile(p):
            data = _read_json(p)
            if isinstance(data, dict) and data.get("structure_type"):
                return data
    return None


def _order_key(name):
    m = re.search(r"(\d+)$", name)
    return (0, int(m.group(1))) if m else (1, name)


MEDIA_EXT = {
    ".mp3": "audio", ".m4a": "audio", ".wav": "audio", ".ogg": "audio", ".aac": "audio",
    ".jpg": "image", ".jpeg": "image", ".png": "image", ".webp": "image", ".gif": "image",
}


def content_dirs(paper_dir):
    try:
        names = [n for n in os.listdir(paper_dir)
                 if n.startswith("content_") and os.path.isdir(os.path.join(paper_dir, n))]
    except OSError:
        return []
    names.sort(key=_order_key)
    return names


def _media(paper_dir, cdir, info):
    """收集这一节可播放的音频 / 可看的图片。"""
    audio, image = None, None
    mat = os.path.join(paper_dir, cdir, "material")
    files = {}
    if os.path.isdir(mat):
        try:
            for n in os.listdir(mat):
                files[n.lower()] = n
        except OSError:
            pass
    for field in ("audio", "askaudio", "aswaudio"):
        v = (info.get(field) or "").strip() if isinstance(info.get(field), str) else ""
        if v and v.lower() in files:
            audio = cdir + "/material/" + files[v.lower()]
            break
    if not audio:
        for low, real in sorted(files.items()):
            if MEDIA_EXT.get(os.path.splitext(low)[1]) == "audio":
                audio = cdir + "/material/" + real
                break
    for field in ("image", "video", "st_pic"):
        v = (info.get(field) or "").strip() if isinstance(info.get(field), str) else ""
        if v and v.lower() in files and MEDIA_EXT.get(os.path.splitext(v.lower())[1]) == "image":
            image = cdir + "/material/" + files[v.lower()]
            break
    if not image:
        for low, real in sorted(files.items()):
            if MEDIA_EXT.get(os.path.splitext(low)[1]) == "image":
                image = cdir + "/material/" + real
                break
    return audio, image


def load_paper(paper_dir, with_options=False, paper_title=None):
    """解析一套试卷。返回 dict：id / sections / counts / rawText / media / passage。"""
    pid = os.path.basename(os.path.normpath(paper_dir))
    grouped = {}
    media = []
    errs = 0

    for cdir in content_dirs(paper_dir):
        data = _content_files(os.path.join(paper_dir, cdir))
        if data is None:
            errs += 1
            continue
        st = (data.get("structure_type") or "").strip()
        if not st.startswith("collector."):
            continue
        key = st[len("collector."):]
        col = COLLECTORS.get(key)
        if col is None:
            continue
        info = data.get("info") or {}
        try:
            items = col(info)
        except Exception:
            errs += 1
            continue
        if not items:
            continue

        # 音频/配图跟着题目走：每道题都能单独听自己那段
        audio, image = _media(paper_dir, cdir, info)
        if audio or image:
            for it in items:
                it["m"] = {"audio": audio, "image": image}
            media.append({"dir": cdir, "key": key, "title": type_title(key),
                          "audio": audio, "image": image})

        grouped.setdefault(key, []).extend(items)

    keys = sorted(grouped, key=lambda k: (type_rank(k), k))
    sections = []
    for k in keys:
        items = grouped[k]
        sections.append({
            "key": k,
            "title": type_title(k),
            "items": items,
            "text": section_text(k, items, with_options),
        })

    counts = {k: len(v) for k, v in grouped.items()}
    title = paper_title or ("试卷 " + pid)
    return {
        "id": pid,
        "title": title,
        "counts": counts,
        "sections": sections,
        "media": media,
        "errors": errs,
        "rawText": render_text(sections, title, with_options),
    }


def paper_mtime(paper_dir):
    """试卷的「下载时间」：取内容文件里最新的 mtime，比目录 mtime 可靠。"""
    best = 0.0
    try:
        best = os.path.getmtime(paper_dir)
    except OSError:
        pass
    for cdir in content_dirs(paper_dir):
        for name in ("content2.json", "content.json", "info.json"):
            p = os.path.join(paper_dir, cdir, name)
            try:
                best = max(best, os.path.getmtime(p))
            except OSError:
                pass
    return best


def summary_counts(paper_dir):
    counts = {}
    for cdir in content_dirs(paper_dir):
        data = _content_files(os.path.join(paper_dir, cdir))
        if not data:
            continue
        st = (data.get("structure_type") or "").strip()
        if not st.startswith("collector."):
            continue
        key = st[len("collector."):]
        if key not in COLLECTORS:
            continue
        info = data.get("info") or {}
        try:
            n = len(COLLECTORS[key](info))
        except Exception:
            n = 0
        if n:
            counts[key] = counts.get(key, 0) + n
    return counts
