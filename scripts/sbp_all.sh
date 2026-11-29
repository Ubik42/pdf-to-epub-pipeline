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
# convert from the archived original in work/<id>/sources (Selfmade links point to delivered SBP EPUBs)
for b in nahan-lu-xun frankenstein-shelley sbp-mixing-audio-4 sbp-operations-research-5 sbp-mankiw-micro-10 sbp-sunbird one-day-all-this-will-be-yours sbp-genius-novel sbp-adler-orchestration-zh sbp-art-of-rigging-vol1-zh sbp-basic-music-theory-yan-tong sbp-basic-music-theory-zhao sbp-mankiw-macro-10-zh sbp-rig-it-right-3-zh sbp-start-writing; do
  e=$(ls work/$b/sources/*.epub 2>/dev/null | head -1)
  [ -n "$e" ] && conv "$b" "$e" || echo "  no archived source: $b"
done
for b in production-pipeline-fundamentals-zh one-day-all-this-will-be-yours-zh nahan-lu-xun frankenstein-shelley sbp-mixing-audio-4 sbp-operations-research-5 sbp-mankiw-micro-10 sbp-sunbird one-day-all-this-will-be-yours sbp-genius-novel sbp-adler-orchestration-zh sbp-art-of-rigging-vol1-zh sbp-basic-music-theory-yan-tong sbp-basic-music-theory-zhao sbp-mankiw-macro-10-zh sbp-rig-it-right-3-zh sbp-start-writing; do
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
