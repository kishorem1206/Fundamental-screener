"""What a rule is: every field a rule must fill in, where each of its limits came from, and which rules may be joined."""
from __future__ import annotations

from dataclasses import dataclass

ORIGINS = {"app": "used in the app today", "def": "a definition or plain arithmetic", "measured": "from our own stored history", "choice": "a judgement the owner agreed to"}
GRADES = ("A", "B", "C")


@dataclass(frozen=True)
class Threshold:
    """A limit and where it came from. `key` is a setting, or empty for a measured table or arithmetic described in `why`."""
    key: str
    origin: str
    why: str


@dataclass(frozen=True)
class Rule:
    id: str
    version: int
    title: str
    pages: tuple[str, ...]
    inputs: str
    formula: str
    needs: str
    thresholds: tuple[Threshold, ...]
    evidence: str
    against: str
    missing: str
    grade: str
    say: dict[str, str]  # class -> sentence; its keys are the classes
    limit: str
    tests: tuple[str, ...]
    means: str = ""  # what it means in plain words, the only source of "What this means"
    private: bool = False  # fixed text only: never in a wording request
    silent: tuple[str, ...] = ()  # classes that are recorded or left out, but have no sentence

    @property
    def classes(self) -> tuple[str, ...]:
        return (*self.say, *self.silent)


@dataclass(frozen=True)
class Pair:
    """Two rules that may be joined when their classes start as given. `kind` is conflicts or together."""
    kind: str
    first: str
    second: str
    when: tuple[tuple[str, str], ...]
    same_side: bool = True
    told_by: str = ""  # the rule whose own sentence already states both sides
