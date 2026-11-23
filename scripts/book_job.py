"""Shared `--job jobs/<id>.toml` loader for the generic EPUB/HTML scripts.

Call load_job() at import time; it consumes --job from sys.argv so each script's own
argparse keeps working unchanged.
"""
import argparse
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_job():
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument('--job', type=Path, required=True)
    known, rest = ap.parse_known_args(sys.argv[1:])
    sys.argv[1:] = rest
    path = known.job if known.job.is_absolute() else ROOT / known.job
    job = tomllib.loads(path.read_text(encoding='utf-8'))
    return job, ROOT / job['paths']['work']
