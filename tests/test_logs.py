"""Log rotation (temp folder). Run: py tests\\test_logs.py"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import start_all as sa

d = Path(tempfile.mkdtemp())
log = d / "m2.log"
log.write_text("x" * 100)
assert not sa.rotate(log, max_bytes=200)                  # small: untouched
log.write_text("a" * 300)
assert sa.rotate(log, max_bytes=200) and not log.exists()
assert (d / "m2.log.1").read_text() == "a" * 300
log.write_text("b" * 300)
assert sa.rotate(log, max_bytes=200)
assert (d / "m2.log.1").read_text() == "b" * 300 and (d / "m2.log.2").read_text() == "a" * 300
log.write_text("c" * 300)
sa.rotate(log, max_bytes=200, keep=2)                     # oldest dropped
assert sorted(p.name for p in d.iterdir()) == ["m2.log.1", "m2.log.2"]
assert (d / "m2.log.2").read_text() == "b" * 300
assert not sa.rotate(d / "missing.log", max_bytes=1)
sa.LOGS = d
(d / "big.log").write_text("z" * (sa.LOG_MAX + 1))
assert sa.rotate_all() == ["big.log"]
print("test_logs: PASS")
