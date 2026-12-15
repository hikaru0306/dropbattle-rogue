"""Execute the existing developer smoke tests without their Windows-only paths."""
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {
    "smoke_smith.py", "smoke_resonate.py", "smoke_gamble.py",
    "smoke_storepend.py", "smoke_suspend.py", "smoke_menu.py",
}
name = sys.argv[1]
assert name in ALLOWED, name
path = ROOT / name
src = path.read_text(encoding="utf-8-sig")
# These scripts have fixed developer-machine paths; keep their assertions intact.
src, count = re.subn(r"(?m)^EXE = .*$", "EXE = None", src)
assert count == 1, name
match = re.search(r'(?m)^URL = "([^"]+)"$', src)
assert match, name
query = urlsplit(match.group(1)).query
url = (ROOT / "index.html").as_uri() + "?" + query + "&nocloud=1&noads=1"
src = src[:match.start()] + "URL = " + repr(url) + src[match.end():]
namespace = {"__name__": "__main__", "__file__": str(path)}
exec(compile(src, str(path), "exec"), namespace)
assert not namespace.get("fails"), namespace.get("fails")
assert not namespace.get("errors"), namespace.get("errors")
