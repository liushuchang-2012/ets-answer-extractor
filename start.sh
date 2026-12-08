#!/usr/bin/env bash
# ETS 试卷答案查看器 —— macOS / Linux 启动脚本
# 只要 Python 3.8+，零第三方依赖。
set -u

cd "$(dirname "$0")" || exit 1

PY=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys;sys.exit(0 if sys.version_info>=(3,8) else 1)' 2>/dev/null; then
    PY="$c"
    break
  fi
done

if [ -z "$PY" ]; then
  cat <<'EOF'

  没有找到 Python 3.8 以上。

  macOS ：brew install python3   （或到 https://www.python.org/downloads/ 下载安装）
  Ubuntu/Debian：sudo apt install python3
  Fedora：sudo dnf install python3

  装好后重新运行 ./start.sh

EOF
  exit 1
fi

echo "  Python : $PY ($("$PY" -V 2>&1))"
echo "  地址   : http://127.0.0.1:8890/"
echo "  Ctrl+C 退出"
echo

exec "$PY" ets_web.py "$@"
