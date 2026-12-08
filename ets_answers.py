# -*- coding: utf-8 -*-
"""ets_answers.py —— E听说(ETS) 试卷答案离线提取（命令行版）

用法：
    python ets_answers.py                    # 最近一套 → ets_answers.txt
    python ets_answers.py all                # 全部试卷（带卷头）
    python ets_answers.py "路径\\586649"     # 指定一套试卷文件夹
    python ets_answers.py "路径\\ETS" all    # 指定数据目录 + 全部
    python ets_answers.py --list             # 只列试卷，不输出文件
    python ets_answers.py --with-options     # 选择题连选项一起输出
    python ets_answers.py --stdout           # 直接打印，不写文件
    python ets_answers.py -o out.txt

纯标准库，完全离线。
"""

import argparse
import os
import sys
import time

import ets_config
from ets_core import (content_dirs, load_paper, paper_mtime, summary_counts)


def newest(dirs):
    return max(dirs, key=paper_mtime) if dirs else None


def find_papers(root):
    """root 是数据目录 → 内含 content_* 的子文件夹即一套试卷；root 本身就是试卷 → 只有它。"""
    if content_dirs(root):
        return [root]
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return []
    out = [os.path.join(root, n) for n in names
           if os.path.isdir(os.path.join(root, n)) and content_dirs(os.path.join(root, n))]
    out.sort(key=paper_mtime, reverse=True)
    return out


def pick(args):
    """返回 (root, 全部试卷, 本次要处理的试卷)。"""
    root = args.target
    rest = list(args.extra)
    mode = args.mode

    # 第一个位置参数也可能是 "all"，或是另一个目录
    if root and root.lower() == "all":
        mode = "all"
        root = rest.pop(0) if rest else None
    elif root and not os.path.isdir(ets_config.expand(root)) and mode == "newest":
        # 既不是目录也不是 all，当成试卷 ID
        if args.id is None:
            args.id = root
        root = rest.pop(0) if rest else None

    if "all" in [r.lower() for r in rest]:
        mode = "all"
        rest = [r for r in rest if r.lower() != "all"]
    if rest:
        root = rest[0]

    root = ets_config.expand(root or ets_config.load_root())
    if not os.path.isdir(root):
        sys.exit("目录不存在：" + str(root))

    papers = find_papers(root)
    if not papers:
        sys.exit("这个目录下没有找到试卷（需要含 content_* 子文件夹）：" + root)

    if args.id:
        hit = [p for p in papers if os.path.basename(os.path.normpath(p)) == args.id]
        if not hit:
            sys.exit("找不到试卷：" + args.id)
        return root, papers, hit

    if mode == "all":
        return root, papers, papers
    return root, papers, [papers[0]]


def fmt_time(ts):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(ts))


def main():
    # Windows 控制台默认 GBK，中文会乱码
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    ap = argparse.ArgumentParser(
        description="E听说(ETS) 试卷答案离线提取",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="示例：python ets_answers.py all --with-options --stdout",
    )
    ap.add_argument("target", nargs="?", default=None, help="试卷文件夹或 ETS 数据目录，默认自动识别")
    ap.add_argument("extra", nargs="*", help="可再补一个 'all' 或目录")
    ap.add_argument("-o", "--output", default=None, help="输出文件，默认 ./ets_answers.txt")
    ap.add_argument("-m", "--mode", choices=["newest", "all"], default="newest", help="默认 newest")
    ap.add_argument("--id", default=None, help="指定试卷 ID（目录名）")
    ap.add_argument("--with-options", action="store_true", help="选择题连选项一起输出")
    ap.add_argument("--stdout", action="store_true", help="打印到屏幕，不写文件")
    ap.add_argument("--list", action="store_true", help="只列试卷清单")
    ap.add_argument("--keep-tags", action="store_true", help="（兼容旧参数，已无作用）")
    args = ap.parse_args()

    root, all_papers, papers = pick(args)

    if args.list:
        print("数据目录：%s" % root)
        print("共 %d 套\n" % len(all_papers))
        for i, p in enumerate(all_papers):
            pid = os.path.basename(os.path.normpath(p))
            print("%s%-14s  %s  %d 节  %s" % (
                "→ " if i == 0 else "  ", pid, fmt_time(paper_mtime(p)),
                len(content_dirs(p)),
                " ".join("%s%d" % (k, v) for k, v in sorted(summary_counts(p).items()))
            ))
        return

    multi = len(papers) > 1
    chunks = []
    for p in papers:
        pid = os.path.basename(os.path.normpath(p))
        title = "%s   （%s）" % (pid, fmt_time(paper_mtime(p))) if multi else None
        data = load_paper(p, with_options=args.with_options, paper_title=title)
        chunks.append(data["rawText"])
        if data["errors"]:
            print("  ! %s 有 %d 个文件解析失败" % (pid, data["errors"]), file=sys.stderr)

    content = "\n".join(chunks)
    if multi:
        content = "E听说 试卷答案（共 %d 套）\n\n%s" % (len(papers), content)

    if args.stdout:
        sys.stdout.write(content)
        return

    out = args.output or os.path.join(ets_config.project_dir(), "ets_answers.txt")
    with open(out, "w", encoding="utf-8-sig", newline="\r\n") as f:
        f.write(content)
    print("已输出：%s（%d 套试卷，%d 字符）" % (out, len(papers), len(content)))
    if len(papers) == 1:
        pid = os.path.basename(os.path.normpath(papers[0]))
        print("试卷：%s" % pid)


if __name__ == "__main__":
    main()
