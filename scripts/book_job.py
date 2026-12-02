"""Task config (jobs/<id>.toml): load, validate, migrate. The rules are in docs/JOB_CONFIG.md.

    python scripts/book_job.py check [jobs/<id>.toml ...]     # all jobs when none given; exit 1 on errors
    python scripts/book_job.py migrate [jobs/<id>.toml ...] [--apply]   # rewrite old key names in place

Scripts load a job with load(path) (old key names are mapped on reading, so old files keep working) or, for
the older scripts that take --job from sys.argv, load_job().
"""
import argparse
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JOBS = ROOT / "jobs"

ROUTES = {
    "epub": "出版社 EPUB，中文：sbp_from_epub",
    "epub-translation": "出版社 EPUB，英文：epub_extract → unit_translation → sbp_from_job",
    "layout": "PDF 版面链：parse_book → layout_pages → 页片段 → layout_assemble → sbp_from_xhtml",
    "score": "扫描乐谱书：score_pages → score_book → sbp_from_xhtml",
    "sbp-reconvert": "以前交付的 EPUB 重做为 SBP：sbp_from_epub",
}
PRIVACY = {"personal", "public-domain"}
TOP = {"id", "title", "short_title", "language", "privacy", "author", "translator", "original_title", "isbn",
       "publisher", "published", "original_date", "edition", "translated", "author_role", "source_note"}
SECTIONS = {"source", "paths", "sbp", "processing",              # standard
            "epub", "score", "layout",                           # per front end
            "quality", "bibliography", "library"}                # older tasks (kept, not extended)
SOURCE_KEYS = {"pdf", "epub", "sha256", "bytes", "pages", "kind", "text_layer", "received_from", "bookmarks",
               "isbn", "edition", "publisher", "supplements"}
PATH_KEYS = {"work", "html", "publish_epub", "selfmade_name", "selfmade_html_name",
             "koodo_key", "original_koodo_key"}
# identity keys that belong to the task config; the map's [book] repeats them only for EPUB input
IDENTITY_IN_MAP = {"title", "creators", "publisher", "date", "identifier", "privacy", "original_date", "language"}

# old name -> new name (applied on load and by migrate)
TOP_ALIASES = {"original_isbn": "isbn"}
SOURCE_ALIASES = {"original_pdf": "received_from", "original_path": "received_from"}
PATH_ALIASES = {"work_dir": "work"}
VALUE_ALIASES = {("privacy", "personal_study_only"): "personal"}


def _rel(p):
    """Absolute paths inside the workbench become relative; backslashes become slashes."""
    s = str(p).replace("\\", "/")
    root = str(ROOT).replace("\\", "/")
    for prefix in (root + "/", root.lower() + "/", root.replace("D:/Text", "D:/text") + "/"):
        if s.lower().startswith(prefix.lower()):
            return s[len(prefix):]
    return s


def normalize(job):
    for old, new in TOP_ALIASES.items():
        if old in job and new not in job:
            job[new] = job.pop(old)
    src = job.get("source", {})
    for old, new in SOURCE_ALIASES.items():
        if old in src and new not in src:
            src[new] = src.pop(old)
    paths = job.setdefault("paths", {})
    for old, new in PATH_ALIASES.items():
        if old in paths and new not in paths:
            paths[new] = _rel(paths.pop(old))
    paths.setdefault("work", f"work/{job.get('id', '')}")
    for (key, old), new in VALUE_ALIASES.items():
        if job.get(key) == old:
            job[key] = new
    return job


def load(path):
    path = Path(path)
    if not path.is_absolute():
        path = ROOT / path
    return normalize(tomllib.loads(path.read_text(encoding="utf-8")))


def load_job():
    """For scripts that read --job from sys.argv and keep their own argparse for the rest."""
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("--job", type=Path, required=True)
    known, rest = ap.parse_known_args(sys.argv[1:])
    sys.argv[1:] = rest
    job = load(known.job)
    return job, ROOT / job["paths"]["work"]


def validate(path):
    """Return (errors, warnings) for one job file."""
    path = Path(path)
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    job = normalize(tomllib.loads(path.read_text(encoding="utf-8")))
    E, W = [], []
    for k in ("id", "title", "language", "privacy"):
        if not job.get(k):
            E.append(f"missing {k}")
    if job.get("id") and job["id"] != path.stem:
        E.append(f"id {job['id']!r} differs from file name {path.stem!r}")
    if job.get("privacy") and job["privacy"] not in PRIVACY:
        E.append(f"privacy {job['privacy']!r} not in {sorted(PRIVACY)}")
    for k in raw:
        if not isinstance(raw[k], dict) and k not in TOP and k not in TOP_ALIASES:
            W.append(f"unknown top-level key {k}")
        if isinstance(raw[k], dict) and k not in SECTIONS:
            W.append(f"unknown section [{k}]")
    for old in TOP_ALIASES:
        if old in raw:
            W.append(f"old key {old} (now {TOP_ALIASES[old]}): run migrate")
    for old in SOURCE_ALIASES:
        if old in raw.get("source", {}):
            W.append(f"old key source.{old} (now source.{SOURCE_ALIASES[old]}): run migrate")
    for old in PATH_ALIASES:
        if old in raw.get("paths", {}):
            W.append(f"old key paths.{old} (now paths.{PATH_ALIASES[old]}): run migrate")
    if raw.get("privacy") in {o for (_, o) in VALUE_ALIASES}:
        W.append(f"old privacy value {raw['privacy']!r}: run migrate")
    if "quality" in raw:
        W.append("[quality] belongs in review/production-record.md, not in the job")

    work = job["paths"]["work"]
    if "\\" in str(raw.get("paths", {}).get("work", "")) or Path(work).is_absolute():
        W.append("paths.work should be relative with forward slashes")
    if not (ROOT / work).is_dir():
        E.append(f"work folder {work} not found")
    src = job.get("source", {})
    orig = src.get("pdf") or src.get("epub")
    route = job.get("processing", {}).get("route")
    if not route:
        W.append(f"processing.route missing (one of {', '.join(ROUTES)})")
    elif route not in ROUTES:
        E.append(f"processing.route {route!r} not in {sorted(ROUTES)}")
    if not orig and route != "sbp-reconvert":
        E.append("source.pdf or source.epub missing")
    if orig:
        if "\\" in orig or Path(orig).is_absolute():
            W.append(f"source path {orig!r}: use a relative path with forward slashes")
        if not _rel(orig).startswith(f"{_rel(work)}/sources/"):
            W.append(f"source {orig!r} is not in {work}/sources/ (SOURCE_ARCHIVE)")
        p = Path(orig) if Path(orig).is_absolute() else ROOT / orig
        if not p.exists():
            E.append(f"source file not found: {orig}")
        if not src.get("sha256"):
            E.append("source.sha256 missing")
        if src.get("pdf") and "text_layer" not in src:
            W.append("source.text_layer missing (PDF): parse_book chooses OCR from it")
    for k in src:
        if k not in SOURCE_KEYS and k not in SOURCE_ALIASES:
            W.append(f"unknown key source.{k}")
    sbp = job.get("sbp", {})
    if not sbp.get("source"):
        E.append("sbp.source missing")
    if route == "sbp-reconvert":
        if not sbp.get("input"):
            E.append("sbp.input missing (the delivered EPUB copy that sbp-reconvert reads)")
        elif not (ROOT / sbp["input"]).exists():
            E.append(f"sbp.input not found: {sbp['input']}")
    paths = job["paths"]
    deliver = job.get("processing", {}).get("deliver", True)
    if deliver and not paths.get("publish_epub"):
        E.append("paths.publish_epub missing")
    for k in paths:
        if k not in PATH_KEYS and k not in PATH_ALIASES:
            W.append(f"paths.{k}: not a standard path (older task)")
    # the map's [book] must not repeat what the job says, for the front ends that read the job
    mp = JOBS / f"{path.stem}.sbp-map.toml"
    if mp.exists() and route in ("layout", "score", "epub-translation"):
        book = tomllib.loads(mp.read_text(encoding="utf-8")).get("book", {})
        dup = sorted(IDENTITY_IN_MAP & set(book))
        if dup:
            W.append(f"{mp.name} [book] repeats {', '.join(dup)}: these come from the job")
    return E, W


def migrate_text(text):
    """Rename old keys line by line, keeping comments and layout."""
    out = []
    section = ""
    for line in text.splitlines(keepends=True):
        m = re.match(r"\s*\[([^\[\]]+)\]\s*$", line)
        if m:
            section = m.group(1).strip()
            out.append(line)
            continue
        km = re.match(r"(\s*)([A-Za-z_][\w-]*)(\s*=\s*)(.*)", line, re.S)
        if km:
            ind, key, eq, rest = km.groups()
            if section == "" and key in TOP_ALIASES:
                key = TOP_ALIASES[key]
            elif section == "source" and key in SOURCE_ALIASES:
                key = SOURCE_ALIASES[key]
            elif section == "processing" and key == "route":
                val = re.match(r"\s*(['\"])(.*?)\1", rest)
                if val and val.group(2) not in ROUTES:
                    key = "route_note"
            elif section == "paths" and key in PATH_ALIASES:
                key = PATH_ALIASES[key]
                rest = re.sub(r"(['\"])(.*?)\1", lambda q: q.group(1) + _rel(q.group(2)) + q.group(1), rest, count=1)
            if section == "" and key == "privacy":
                for (_, old), new in VALUE_ALIASES.items():
                    rest = rest.replace(f'"{old}"', f'"{new}"').replace(f"'{old}'", f"'{new}'")
            if ((section == "paths" and key in ("work", "html")) or (section == "source" and key in ("pdf", "epub"))
                    or (section == "sbp" and key in ("source", "input", "front"))):
                rest = re.sub(r"(['\"])(.*?)\1", lambda q: q.group(1) + _rel(q.group(2)) + q.group(1), rest, count=1)
            line = f"{ind}{key}{eq}{rest}"
        out.append(line)
    return "".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "migrate"])
    ap.add_argument("jobs", nargs="*", type=Path)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    files = a.jobs or sorted(p for p in JOBS.glob("*.toml") if not p.name.endswith(".sbp-map.toml"))
    files = [f if f.is_absolute() else ROOT / f for f in files]
    if a.cmd == "migrate":
        for f in files:
            old = f.read_text(encoding="utf-8")
            new = migrate_text(old)
            if new != old:
                print(("rewrote " if a.apply else "would rewrite ") + f.name)
                if a.apply:
                    f.write_text(new, encoding="utf-8")
        return 0
    bad = 0
    for f in files:
        E, W = validate(f)
        if E or W:
            print(f"{f.name}: {len(E)} error, {len(W)} warning")
            for e in E:
                print("  ERROR", e)
            for w in W:
                print("  warn ", w)
        bad += len(E)
    print(f"{len(files)} jobs, {bad} errors")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
