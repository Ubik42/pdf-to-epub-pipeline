"""Wrap English phrases that end in ! or ? inside Chinese text with <span lang="en"> (page fragments).

    python scripts/layout_mark_english.py work/<id>/editing/pages [--dry-run]

Chinese punctuation rules (SBP-ZH-002) treat a half-width ! or ? in Chinese text as an error; in these books
they belong to English labels quoted from the score ("swing!", "Can you play … hands together?"). Text inside
elements that already carry lang (or class sbp-original) and attribute values are left alone.
"""
import re
import sys
from pathlib import Path

from lxml import etree

PHRASE = re.compile(r"(?<![A-Za-z0-9'’_])((?=[0-9 _]*[A-Za-z])[A-Za-z0-9][A-Za-z0-9 ,.'’_\-]*[!?])")


def has_lang(el):
    while el is not None:
        if el.get("lang") or "sbp-original" in (el.get("class") or ""):
            return True
        el = el.getparent()
    return False


def split(text):
    """-> list of str / ('en', phrase) items, or None when nothing to wrap."""
    if not text or not re.search(r"[一-鿿（），。；：“”]", text) and not PHRASE.search(text):
        return None
    parts, pos = [], 0
    for m in PHRASE.finditer(text):
        parts.append(text[pos:m.start()])
        parts.append(("en", m.group(1)))
        pos = m.end()
    if pos == 0:
        return None
    parts.append(text[pos:])
    return parts


def span(phrase):
    s = etree.Element("span")
    s.set("lang", "en")
    s.text = phrase
    return s


def process(root):
    n = 0
    for el in list(root.iter()):
        if not isinstance(el.tag, str) or el.tag in ("page",) and False:
            continue
        # el.text
        if el.text and not has_lang(el):
            parts = split(el.text)
            if parts:
                el.text = parts[0]
                at = 0
                prev = None
                for p in parts[1:]:
                    if isinstance(p, tuple):
                        s = span(p[1])
                        el.insert(at, s)
                        at += 1
                        prev = s
                        n += 1
                    else:
                        prev.tail = (prev.tail or "") + p
        # el.tail belongs to the parent's language context
        parent = el.getparent()
        if el.tail and parent is not None and not has_lang(parent):
            parts = split(el.tail)
            if parts:
                el.tail = parts[0]
                idx = parent.index(el)
                prev = el
                for p in parts[1:]:
                    if isinstance(p, tuple):
                        s = span(p[1])
                        idx += 1
                        parent.insert(idx, s)
                        prev = s
                        n += 1
                    else:
                        prev.tail = (prev.tail or "") + p
    return n


def main():
    d = Path(sys.argv[1])
    dry = "--dry-run" in sys.argv
    total = 0
    for f in sorted(d.glob("p*.xhtml")):
        tree = etree.parse(str(f))
        n = process(tree.getroot())
        if n:
            total += n
            print(f.name, n)
            if not dry:
                f.write_bytes(etree.tostring(tree, encoding="utf-8"))
    print("wrapped", total)


if __name__ == "__main__":
    main()
