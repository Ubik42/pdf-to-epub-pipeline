#!/usr/bin/env python3
"""Resume-safe, local-only English-to-Chinese translation of extracted PDF blocks."""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from native_book import load_translations


SYSTEM = """你是 Maya 动画绑定教材的中译编辑。将接下来的英文原文完整、准确地译为简体中文，只输出译文。
规则：不得省略步骤、数字、图号或警告；不要增添原文没有的解释。Maya 菜单、命令、节点/属性名、文件名、脚本名、变量名保持英文原样；普通技术术语按固定译法：rig=绑定系统，rigging=角色绑定，joint=关节，skin/​skinning=蒙皮，deformer=变形器，controller/control=控制器，blendshape=融合变形，set driven key=驱动关键帧，outliner=大纲视图，Node Editor=节点编辑器，pivot=枢轴，hierarchy=层级，constraint=约束，FK=正向运动学，IK=反向运动学，edgeloop=边线环。首次出现可保留英文括注。保持原段落的语气和指令顺序；原文为标题或图注时写成标题或图注，不要擅自补充正文。""".replace("\u200b", "")


def request_translation(endpoint: str, model: str, source: str, timeout: int,
                        before: str = "", after: str = "") -> str:
    prompt = "请只翻译【目标文字】；上下文仅供理解，不要把上下文重复写入译文。\n"
    if before:
        prompt += "【前文】" + before[-180:] + "\n"
    prompt += "【目标文字】" + source + "\n"
    if after:
        prompt += "【后文】" + after[:180] + "\n"
    body = {
        "model": model,
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": prompt}],
        "temperature": 0.1,
        "top_p": 0.9,
        "max_tokens": min(4096, max(160, int(len(source) * 1.6))),
        "stream": False,
    }
    req = urllib.request.Request(endpoint, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as response:
        result = json.load(response)
    return result["choices"][0]["message"]["content"].strip()


def audit(source: str, translated: str) -> list[str]:
    warnings: list[str] = []
    if not translated:
        warnings.append("empty")
    if len(source) > 180 and len(translated) < len(source) * .18:
        warnings.append("possible-omission")
    if len(source) > 80 and len(translated) > len(source) * 2:
        warnings.append("possible-expansion")
    tokens = re.findall(r"(?<![A-Za-z])\d+(?:\.\d+)?(?![A-Za-z])", source)
    missing = [token for token in set(tokens) if token not in translated]
    if missing:
        warnings.append("missing-numbers:" + ",".join(sorted(missing)[:12]))
    if len(source) > 80 and not re.search(r"[\u4e00-\u9fff]", translated):
        warnings.append("no-chinese")
    if "\ufffd" in source:
        warnings.append("source-replacement-character")
    return warnings


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8080/v1/chat/completions")
    parser.add_argument("--model", default="Qwen3-4B-Instruct-2507-Q4_K_M")
    parser.add_argument("--first-page", type=int, default=1)
    parser.add_argument("--last-page", type=int, default=100000)
    parser.add_argument("--max-blocks", type=int, default=0)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--repair-warnings", action="store_true", help="Retry suspicious completed blocks and append a replacement")
    parser.add_argument("--force", action="store_true", help="Retranslate selected page range; keep prior records for audit")
    parser.add_argument("--legacy-model-route", action="store_true", help="Explicitly authorized historical route only")
    args = parser.parse_args()
    if not args.legacy_model_route:
        raise SystemExit("Batch model translation is disabled by default. Use current-assistant direct translation; historical exceptions require --legacy-model-route.")
    source = json.loads((args.work / "source.json").read_text(encoding="utf-8"))
    output = args.work / "translations.jsonl"
    done = load_translations(output)
    suspect: set[str] = set()
    if args.repair_warnings:
        for page in source["pages"]:
            for block in page["blocks"]:
                result = done.get(block["id"])
                if result is not None and any(w.startswith(("possible-omission", "possible-expansion", "no-chinese"))
                                              for w in audit(block.get("source", ""), result)):
                    suspect.add(block["id"])
    count = 0
    text_blocks = [block for page in source["pages"] for block in page["blocks"] if block["kind"] != "image"]
    neighbours = {block["id"]: (
        text_blocks[i - 1]["source"] if i else "",
        text_blocks[i + 1]["source"] if i + 1 < len(text_blocks) else "",
    ) for i, block in enumerate(text_blocks)}
    with output.open("a", encoding="utf-8") as handle:
        for page in source["pages"]:
            n = page["pdf_page"]
            if not args.first_page <= n <= args.last_page:
                continue
            for block in page["blocks"]:
                if block["kind"] == "image" or (block["id"] in done and not args.force and
                                                (not args.repair_warnings or block["id"] not in suspect)):
                    continue
                before, after = "", ""
                for attempt in range(3):
                    try:
                        translated = request_translation(args.endpoint, args.model, block["source"], args.timeout,
                                                         before, after)
                        if not translated:
                            raise ValueError("empty model response")
                        break
                    except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as error:
                        if attempt == 2:
                            raise RuntimeError(f"{block['id']}: {error}") from error
                        time.sleep(2 * (attempt + 1))
                record = {"id": block["id"], "pdf_page": n, "source": block["source"],
                          "translation": translated, "model": args.model,
                          "warnings": audit(block["source"], translated),
                          "translated_at": datetime.now(timezone.utc).isoformat()}
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                handle.flush()
                done[block["id"]] = translated
                count += 1
                if count % 10 == 0 or record["warnings"]:
                    print(f"{block['id']} 完成；本次 {count} 块；待核 {len(record['warnings'])}", flush=True)
                if args.max_blocks and count >= args.max_blocks:
                    return
        for index, (level, label, _) in enumerate(source["toc"]):
            key = f"toc-{index + 1}"
            if key in done:
                continue
            translated = request_translation(args.endpoint, args.model, label, args.timeout)
            record = {"id": key, "source": label, "translation": translated,
                      "model": args.model, "warnings": audit(label, translated),
                      "translated_at": datetime.now(timezone.utc).isoformat()}
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()
            count += 1
            if count % 10 == 0:
                print(f"{key} 完成；本次 {count} 块", flush=True)


if __name__ == "__main__":
    main()
