"""The ratio definitions in `registry.yaml`, checked when loaded."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

_FILE = Path(__file__).with_name("registry.yaml")
DIRECTIONS = {"higher", "lower", "context"}
KINDS = {"provider", "calculated", "entity", "reported", "current", "missing"}


@dataclass(frozen=True)
class Ratio:
    id: str
    label: str
    unit: str
    direction: str          # higher | lower | context (context is never ranked)
    kind: str
    formula: str
    source_class: str       # A | B | C
    ref: str                # row in docs/audits/industry-ratios/SOURCE_VERIFICATION_REGISTER.md
    page: tuple[str, ...]   # labels on the reference page
    key: str | None = None  # stored metric, for provider, reported and current figures
    why: str | None = None  # why there is no figure, for `missing`
    provider: str = "SCREENER"      # or NSE: the company's own results filing


@lru_cache(maxsize=1)
def _load() -> tuple[str, dict[str, Ratio], dict[str, str]]:
    raw = yaml.safe_load(_FILE.read_text(encoding="utf-8"))
    ratios: dict[str, Ratio] = {}
    by_label: dict[str, str] = {}
    for rid, r in raw["ratios"].items():
        ratio = Ratio(id=rid, label=r["label"], unit=r["unit"], direction=r["direction"], kind=r["kind"], formula=r["formula"],
                      source_class=r["class"], ref=r["ref"], page=tuple(r["page"]), key=r.get("key"), why=r.get("why"), provider=r.get("provider", "SCREENER"))
        if ratio.direction not in DIRECTIONS or ratio.kind not in KINDS or ratio.source_class not in {"A", "B", "C"}:
            raise ValueError(f"{rid}: unknown direction, kind or class")
        if (ratio.kind == "missing") != bool(ratio.why):
            raise ValueError(f"{rid}: `why` goes with kind missing, and only with it")
        if ratio.kind in {"provider", "reported"} and not ratio.key:
            raise ValueError(f"{rid}: needs the stored metric's key")
        for label in ratio.page:
            if label in by_label:
                raise ValueError(f"page label {label!r} is on both {by_label[label]} and {rid}")
            by_label[label] = rid
        ratios[rid] = ratio
    return str(raw["version"]), ratios, by_label


def version() -> str:
    return _load()[0]


def ratios() -> dict[str, Ratio]:
    return _load()[1]


def get(ratio_id: str) -> Ratio:
    return _load()[1][ratio_id]


def id_for_page_label(label: str) -> str | None:
    return _load()[2].get(label)
