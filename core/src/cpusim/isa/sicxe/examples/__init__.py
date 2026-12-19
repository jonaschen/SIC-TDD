"""Example SIC/XE programs shipped with the package (used by tests, lessons and the UI)."""

from importlib.resources import files


def load(name: str) -> str:
    """Return the source of ``<name>.asm``."""
    return (files(__package__) / f"{name}.asm").read_text(encoding="utf-8")


def names() -> list[str]:
    return sorted(p.name[:-4] for p in files(__package__).iterdir() if p.name.endswith(".asm"))
