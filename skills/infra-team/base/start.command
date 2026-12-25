#!/bin/sh
# Shared base: double-click this file to start the app of this folder; on Linux run: sh start.command
cd "$(dirname "$0")" || exit 1
found=
for py in python3 /opt/homebrew/bin/python3 /usr/local/bin/python3 python; do
  if "$py" -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then found=$py; break; fi
done
if [ -z "$found" ]; then
  echo 'Python 3.9 or later is needed. Install it, then open this file again:'
  echo 'Python 3.9 이상이 필요합니다. 설치한 뒤 이 파일을 다시 열어 주세요:'
  echo '  https://www.python.org/downloads/'
  read -r _
  exit 1
fi
for app in *_server.py; do [ -f "$app" ] && break; done
"$found" -B "$app" --open "$@" || { read -r _; exit 1; }
