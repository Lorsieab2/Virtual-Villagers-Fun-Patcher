"""pytest plugin (laptop run only, not in the repo): keep or drop the node ids listed in VVFP_SELECT_LIST.
A line that is a bare file path (tests/test_x.py) matches every test of that file."""
import os


def pytest_collection_modifyitems(config, items):
    path = os.environ.get("VVFP_SELECT_LIST")
    if not path:
        return
    keep_listed = os.environ.get("VVFP_SELECT_MODE", "keep") == "keep"
    wanted = {line.strip() for line in open(path, encoding="utf-8") if line.strip()}
    kept, dropped = [], []
    for item in items:
        nid = item.nodeid.replace("\\", "/")
        listed = nid in wanted or nid.split("::")[0] in wanted
        (kept if listed == keep_listed else dropped).append(item)
    if dropped:
        config.hook.pytest_deselected(items=dropped)
        items[:] = kept
