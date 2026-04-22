"""Generate common username variations used for OSINT pivoting."""

from __future__ import annotations

_SUFFIXES = ["", "1", "2", "01", "007", "_", "-", ".", "_official", ".official", "real"]
_PREFIXES = ["", "_", "the_", "real_", "its_", "mr", "i_"]


def variations(username: str, *, limit: int = 40) -> list[str]:
    base = username.strip().lstrip("@").lower()
    seen: set[str] = set()
    out: list[str] = []

    def add(v: str) -> None:
        if 2 <= len(v) <= 64 and v not in seen:
            seen.add(v)
            out.append(v)

    add(base)
    # Capitalizations
    add(base.capitalize())
    add(base.upper())

    # Leetspeak-ish
    leet = base.replace("a", "4").replace("e", "3").replace("i", "1").replace("o", "0").replace("s", "5")
    if leet != base:
        add(leet)

    # Simple suffixes/prefixes
    for s in _SUFFIXES:
        add(f"{base}{s}")
    for p in _PREFIXES:
        if p:
            add(f"{p}{base}")

    # Common separators
    if "_" in base:
        add(base.replace("_", "."))
        add(base.replace("_", "-"))
        add(base.replace("_", ""))
    if "." in base:
        add(base.replace(".", "_"))
        add(base.replace(".", "-"))
    if "-" in base:
        add(base.replace("-", "_"))

    return out[:limit]
