"""Shared by all tests: one copy of each placeholder footage set per run (scripts/gen_placeholder.py), also across xdist
workers."""
import os, tempfile

_dir = os.path.join(tempfile.gettempdir(), "crewreel-placeholder")
os.makedirs(_dir, exist_ok=True)
os.environ.setdefault("CREWREEL_PH_CACHE", _dir)
