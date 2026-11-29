#!/usr/bin/env bash
# Reconvert, lint and (optionally) build every SBP test book. Usage: bash scripts/sbp_all.sh [build]
# Books under work/ are local only; this list is the SBP regression set.
set -u
cd "$(dirname "$0")/.."
export PYTHONIOENCODING=utf-8
S="D:/text/Selfmade"; B="D:/text/BookInbox"
conv() { python scripts/sbp_from_epub.py "$2" --id "$1" > /dev/null 2>&1 || echo "  convert failed: $1"; }
python scripts/sbp_from_job.py --job jobs/production-pipeline-fundamentals-zh.toml > /dev/null 2>&1 || echo "  convert failed: pilot"
python scripts/sbp_from_job.py --job jobs/one-day-all-this-will-be-yours-zh.toml > /dev/null 2>&1 || echo "  convert failed: one-day zh"
conv nahan-lu-xun work/nahan-lu-xun/sources/pg27166-images-3.epub
conv frankenstein-shelley "$B/Frankenstein -- Mary Wollstonecraft Shelley -- Project Gutenberg 42324.epub"
conv sbp-mixing-audio-4 "$S/混音指南（第4版）.epub"
conv sbp-operations-research-5 "$S/运筹学（第5版）.epub"
conv sbp-mankiw-micro-10 "$S/经济学原理（第10版）微观经济学分册（校对稿）.epub"
conv sbp-sunbird "$S/太阳鸟--郁秀.epub"
conv one-day-all-this-will-be-yours "work/one-day-all-this-will-be-yours/sources/One Day All This Will Be Yours (Adrian Tchaikovsky) (z-library.sk, 1lib.sk, z-lib.sk).epub"
conv sbp-genius-novel "$B/天才基本法 -- 长洱 [长洱] -- 2019 -- d18c4b70592d8eab8f0ef70ff8ab44a5 -- Anna’s Archive.epub"
for b in production-pipeline-fundamentals-zh nahan-lu-xun frankenstein-shelley sbp-mixing-audio-4 \
         sbp-operations-research-5 sbp-mankiw-micro-10 sbp-sunbird sbp-genius-novel one-day-all-this-will-be-yours one-day-all-this-will-be-yours-zh; do
  python scripts/sbp_lint.py "work/$b/source" --json "work/$b/review/sbp/lint.json" --max-show 0 > /dev/null
  python - "$b" <<'PY'
import json, sys, collections
b = sys.argv[1]
d = json.load(open(f'work/{b}/review/sbp/lint.json', encoding='utf-8'))
r = json.load(open(f'work/{b}/review/sbp/convert-report.json', encoding='utf-8'))
c = collections.Counter((f['rule'], f['severity'][0]) for f in d['findings'])
err = sum(v for (k, s), v in c.items() if s == 'e')
print(f"{b:38s} docs={len(r['documents']):4d} E={err:3d}", dict(sorted((f'{k}{s}', v) for (k, s), v in c.items())))
PY
  if [ "${1:-}" = "build" ]; then
    python scripts/sbp_build.py "work/$b/source" --check 2>&1 | python -c "
import sys, json
t = sys.stdin.read(); i = t.find('epubcheck:')
d = json.loads(t[i + 10:]) if i >= 0 else {}
print('    epubcheck', d.get('fatal'), d.get('error'), d.get('warning'), d.get('messages', [])[:2])"
  fi
done
