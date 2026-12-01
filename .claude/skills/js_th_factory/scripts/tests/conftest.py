"""memory.md L38: a skipped test hid a crash (deepdive_factory without 'import snapshot as S') - every run lists
the skipped tests with their reason, so a missing data root is seen, not silent."""


def pytest_terminal_summary(terminalreporter):
    skipped = terminalreporter.stats.get("skipped") or []
    if not skipped:
        return
    terminalreporter.section("SKIPPED %d test(s) - not checked on this machine (memory.md L38)" % len(skipped), sep="!")
    for r in skipped:
        reason = r.longrepr[2] if isinstance(r.longrepr, tuple) else str(r.longrepr)
        terminalreporter.write_line("  %s - %s" % (r.nodeid, reason))
