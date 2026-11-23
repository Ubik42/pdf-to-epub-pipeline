#!/usr/bin/env python3
"""Audit page coverage and local-translation anomalies before publishing an EPUB."""

from __future__ import annotations

import argparse
from difflib import SequenceMatcher
import json
import re
from collections import Counter
from pathlib import Path

from native_book import load_effective_translations
from translate_native import audit


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    source = json.loads((args.work / "source.json").read_text(encoding="utf-8"))
    translations = load_effective_translations(args.work)
    blocks = [block for page in source["pages"] for block in page["blocks"] if block["kind"] != "image"]
    missing = [block["id"] for block in blocks if block["id"] not in translations]
    missing_toc = [f"toc-{i}" for i in range(1, len(source["toc"]) + 1)
                   if f"toc-{i}" not in translations]
    issues = []
    duplicate_candidates = []
    for block in blocks:
        result = translations.get(block["id"])
        if result is not None:
            for warning in audit(block["source"], result):
                if warning == "no-chinese" and (
                    re.fullmatch(r"[\d\W]+|ISBN[:\s\d\-A-Za-z()]+", block["source"])
                    or "http" in block["source"]
                    or ("$" in block["source"] and ";" in block["source"])
                ):
                    continue
                issues.append({"id": block["id"], "warning": warning,
                               "source": block["source"][:180], "translation": result[:180]})
    for first, second in zip(blocks, blocks[1:]):
        left = translations.get(first["id"], "")
        right = translations.get(second["id"], "")
        if len(left) < 50 or len(right) < 50:
            continue
        tail, head = left[-500:], right[:500]
        match = SequenceMatcher(None, tail, head).find_longest_match()
        if match.size >= 45:
            duplicate_candidates.append({"first": first["id"], "second": second["id"],
                                         "shared": tail[match.a:match.a + match.size][:120]})
    report = {
        "source_sha256": source["source_sha256"], "pdf_pages": len(source["pages"]),
        "source_text_blocks": len(blocks), "translated_text_blocks": len(blocks) - len(missing),
        "missing_text_ids": missing, "toc_entries": len(source["toc"]),
        "missing_toc_ids": missing_toc, "image_blocks": sum(
            block["kind"] == "image" for page in source["pages"] for block in page["blocks"]),
        "issues_by_type": dict(Counter(i["warning"].split(":")[0] for i in issues)),
        "issues": issues, "duplicate_candidates": duplicate_candidates,
    }
    (args.work / "translation-audit.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items()
                      if key not in {"missing_text_ids", "missing_toc_ids", "issues", "duplicate_candidates"}}, ensure_ascii=False))
    print(f"重复片段候选：{len(duplicate_candidates)}")
    if missing or missing_toc:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
