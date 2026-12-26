"""Corrected revisions of reports that were already made, beside the originals (user, 26 Dec 2026).

    python -m scripts.report_ui.revise_reports INPUTS [--ids ID ...] [--offline] [--out reports/revisions] [--draw-only]

INPUTS holds one FA-….json per report: its analysis and its saved answers, frozen before anything was corrected. Each is put right from its own
evidence (app/reporting/revise.py); then the free models are asked once which of its facts to show (app/llm/narrative.py).

    OUT/answers/<key>.json              what a model answered. Key: report, input, facts, prompt and models. Written the moment it arrives, so a
                                        stopped batch goes on where it was, and a change of the checks alone asks nothing again.
    OUT/<report>/r<n>/payload.json.gz   the corrected report
                      report-r<n>.pdf   as printed
                      manifest.json     what changed and why, sources, sentences kept and refused, calls, layout faults
    OUT/batch.json                      the batch as a whole

A revision is never written over by one with other content; only one marked incomplete makes room for its complete self. The database is opened
read-only, the files of `reports/` are not touched, and only Groq's free models are asked: the first answer's limits must be the free tier's."""
from __future__ import annotations

import argparse
import asyncio
import gzip
import hashlib
import json
import os
import sys
import threading
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from app.jobs import free_models

os.environ.update(free_models.env())       # before the settings are read

from sqlalchemy import text  # noqa: E402

from app.config import config  # noqa: E402
from app.fundamental.interpretation import said_amounts  # noqa: E402
from app.infrastructure.database.client import get_db  # noqa: E402
from app.llm import narrative  # noqa: E402
from app.llm.client import LLMClient  # noqa: E402
from app.reporting import revise  # noqa: E402

FREE = ("openai/gpt-oss-20b", "openai/gpt-oss-120b")
FREE_TOKENS_A_MINUTE = 30_000       # the paid tier starts far above; the free one gave 8,000 on 27 Dec 2026
LONGEST_WAIT = 90.0                 # a wait beyond this is the day's limit, not the minute's: the model is left alone for this run
WAITS = 4


class NotFree(BaseException):
    """Stops the batch: not an Exception, so no retry on the way up takes it for a fault that passes."""


def _seconds(said: str | None) -> float:
    """Groq's "7.66s", "2m59.56s", "1h2m3s", "120ms" in seconds."""
    if not said:
        return 0.0
    total, number = 0.0, ""
    said = said.replace("ms", "u")
    for c in said:
        if c.isdigit() or c == ".":
            number += c
        elif number:
            total, number = total + float(number) * {"h": 3600, "m": 60, "s": 1, "u": 0.001}.get(c, 0), ""
    return total + (float(number) if number else 0.0)


class Gate:
    """One model's limits as its own answers tell them: one call at a time, and none before the room for it is there."""

    def __init__(self, model: str):
        self.model, self.lock, self.ready, self.gone, self.limits = model, threading.Lock(), 0.0, None, {}
        self.calls = self.waits = 0
        self.need = 6_000.0

    def read(self, headers) -> None:
        h = {k: headers.get(f"x-ratelimit-{k}") for k in ("limit-tokens", "remaining-tokens", "reset-tokens", "limit-requests", "remaining-requests")}
        self.limits = h
        if h["limit-tokens"] and float(h["limit-tokens"]) > FREE_TOKENS_A_MINUTE:
            raise NotFree(f"{self.model}: {h['limit-tokens']} tokens a minute is not the free tier")
        if h["remaining-tokens"] and float(h["remaining-tokens"]) < self.need:
            self.ready = time.monotonic() + min(_seconds(h["reset-tokens"]), 60.0)


class Paced(LLMClient):
    """The app's client for the free models, held to their limits. Two of these with the models the other way round make the batch's two lanes."""

    def __init__(self, first: str, second: str, gates: dict[str, Gate]):
        super().__init__("groq")
        self._model, self._second_model, self._fallback_client, self.gates = first, second, None, gates

    def _answer(self, client, model, used_fallback, max_tokens, kwargs):
        from openai import RateLimitError

        gate = self.gates[model]
        with gate.lock:
            if gate.gone:
                raise gate.gone
            for left in range(WAITS, -1, -1):
                time.sleep(max(0.0, gate.ready - time.monotonic()))
                gate.calls += 1
                try:
                    raw = client.with_options(max_retries=0).chat.completions.with_raw_response.create(model=model, max_tokens=max_tokens or config.llm_max_tokens, **kwargs)
                except RateLimitError as e:
                    wait = _seconds(e.response.headers.get("retry-after")) or 20.0
                    if wait > LONGEST_WAIT or not left:
                        gate.gone = e
                        raise
                    gate.waits += 1
                    gate.ready = time.monotonic() + wait + 0.5
                    continue
                gate.read(raw.headers)
                answer = raw.parse()
                self.last_token_count = answer.usage.total_tokens if answer.usage else None
                self.last_used_fallback, self._tls.model = used_fallback, model
                return answer.choices[0].message.content or ""


def _sha(value) -> str:
    return hashlib.sha256((value if isinstance(value, bytes) else json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode())).hexdigest()


def _write(path: Path, value) -> None:
    """Whole or not at all: a batch stopped in the middle leaves no half file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(value, ensure_ascii=False, indent=1, default=str).encode()
    new = path.with_name(path.name + ".new")
    new.write_bytes(gzip.compress(body, mtime=0) if path.suffix == ".gz" else body)
    new.replace(path)


def _read(path: Path) -> dict:
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)


VERSIONS = {"prompt": narrative.PROMPT_VERSION, "extraction": f"{revise.VERSION}/{said_amounts.VERSION}", "validation": narrative.VERSION}


def _place(home: Path, key: str) -> tuple[Path, dict | None]:
    """Where this result goes, and its manifest when it is there already. An incomplete revision is the only kind that is replaced."""
    n = 1
    while (home / f"r{n}" / "manifest.json").exists():
        had = _read(home / f"r{n}" / "manifest.json")
        if had["status"] == "COMPLETE" and had["key"] == key:
            return home / f"r{n}", had
        if had["status"] != "COMPLETE":
            return home / f"r{n}", None
        n += 1
    return home / f"r{n}", None


def one(path: Path, out: Path, client, seen: dict) -> dict:
    """One report: corrected, its facts put to a model, the answer checked, the revision and its manifest written."""
    raw = path.read_bytes()
    payload, ident = json.loads(raw), path.stem
    started, input_sha = time.monotonic(), _sha(raw)
    asked: dict = {}

    def choose(company, facts, scores):
        key = _sha([ident, input_sha, narrative.prompt(company, facts, scores), sorted(FREE), narrative.PROMPT_VERSION])[:24]
        file = out / "answers" / f"{ident}-{key}.json"
        asked["key"] = key
        if file.exists():
            asked.update(_read(file), reused=True)
        elif client is None:
            asked.update(answer=None, model=None, tokens=None, tries=[{"model": None, "code": "API_ERROR", "detail": "no model was asked in this run", "seconds": 0}], reused=False)
        else:
            asked.update(narrative.ask(client, company, facts, scores), reused=False)
            if asked["answer"] is not None:
                _write(file, {k: asked[k] for k in ("answer", "model", "tries", "tokens")} | {"report": ident, "at": datetime.now(timezone.utc).isoformat()})
        return narrative.told(asked, company, facts, scores)

    db = get_db()
    try:
        db.execute(text("set transaction read only"))
        new, log = revise.revise(db, payload, choose)
    finally:
        db.rollback()
        db.close()
    was, now = payload["analysis"], new["analysis"]
    check = now["consistency"]
    said = next((x for x in log if x["what"] == "commentary chosen again"), {})
    old = next((x for x in log if x["what"] == "commentary"), {})
    complete = asked.get("answer") is not None
    result = {
        "report": ident, "symbol": was["company_info"].get("symbol"), "status": "COMPLETE" if complete else "INCOMPLETE",
        "why": None if complete else "no free model answered; the statements were chosen by rule, and the next run asks again",
        "key": _sha([ident, input_sha, asked.get("model"), VERSIONS, _sha(new)])[:24], "versions": VERSIONS,
        "input": {"file": path.name, "sha256": input_sha, "made": was.get("started_at") or was.get("created_at")},
        "scores": {"same": was.get("scores") == now.get("scores"), "overall": (now.get("scores") or {}).get("overall"), "changed": {k: [v, (now.get("scores") or {}).get(k)] for k, v in (was.get("scores") or {}).items() if v != (now.get("scores") or {}).get(k)}},
        "changed": [x for x in log if not x["what"].startswith("commentary")],
        "sources": {"price": {k: ((now.get("company_info") or {}).get("current_price") or {}).get(k) for k in ("source", "session", "price_kind")}, "ratios": (now.get("metrics") or {}).get("_metric_sources"),
                    "peers' P/E": sorted({p.get("pe_source") or "not recorded" for p in (now.get("peers") or {}).get("peers") or [] if p.get("pe_ratio") is not None})},
        "saved commentary": {k: old.get(k) for k in ("facts", "kept", "taken out", "audit")},
        "commentary": {"evidence": said.get("evidence"), "accepted": [a for a in said.get("audit") or [] if a["result"] == "ACCEPTED"], "rejected": [a for a in said.get("audit") or [] if a["result"] == "REJECTED"]},
        "model": {"asked": None if client is None else [client._model, client._second_model], "answered": asked.get("model"), "tokens": asked.get("tokens"), "reused": asked.get("reused"), "tries": asked.get("tries"), "answer": asked.get("key")},
        "cross_check": {k: check.get(k) for k in ("repeated", "matches", "discrepancies", "different", "incomparable")},
    }
    folder, had = _place(out / ident, result["key"])
    if had:
        seen[ident] = {**had, "again": True}
        return had
    for left in folder.glob("*") if folder.exists() else ():       # what an incomplete run of this batch left here
        left.unlink()
    _write(folder / "payload.json.gz", new)
    result["revision"], result["seconds"] = folder.name, round(time.monotonic() - started, 1)
    _write(folder / "manifest.json", result)
    seen[ident] = result
    return result


async def draw(folders: list[Path], at_once: int = 6) -> None:
    from playwright.async_api import async_playwright

    from app.reporting.html_export_service import read_template
    from scripts.report_ui import layout, parity

    template, gate = read_template(), asyncio.Semaphore(at_once)
    with ProcessPoolExecutor(4) as apart:      # the PDF reader is not made for threads
        await _all(async_playwright, template, gate, apart, folders, layout, parity)


async def _all(async_playwright, template, gate, apart, folders, layout, parity) -> None:
    async with async_playwright() as p:
        browser = await p.chromium.launch()

        async def go(folder: Path) -> None:
            async with gate:
                pdf = folder / f"report-{folder.name}.pdf"
                drawn = await parity.draw(browser, parity.fill(template, _read(folder / "payload.json.gz")), pdf)
                missing = await asyncio.to_thread(parity.missing_in_pdf, drawn["text"], pdf)
                look = await asyncio.get_running_loop().run_in_executor(apart, layout.check, str(pdf))
                m = _read(folder / "manifest.json")
                m["pdf"] = {"file": pdf.name, "sha256": _sha(pdf.read_bytes()), "pages": look["pages"], "faults": look["faults"], "not printed": missing, "template": _sha(template.encode())[:16]}
                _write(folder / "manifest.json", m)

        await asyncio.gather(*[go(f) for f in folders])
        await browser.close()


def main(argv: list[str]) -> int:
    ask = argparse.ArgumentParser()
    ask.add_argument("inputs", type=Path)
    ask.add_argument("--ids", nargs="*")
    ask.add_argument("--offline", action="store_true", help="no model is asked: stored answers and rules only")
    ask.add_argument("--no-draw", action="store_true")
    ask.add_argument("--out", type=Path, default=Path("reports/revisions"))
    a = ask.parse_args(argv)
    files = [f for f in sorted(a.inputs.glob("FA-*.json")) if not a.ids or f.stem in a.ids or f.stem[-3:] in a.ids]
    if not a.offline and (config.llm_primary != "groq" or "api.groq.com" not in config.llm_api_base_url or {config.llm_model, config.assistant_fallback_model} != set(FREE)):
        print("Not started: the settings do not name Groq's two free models.")
        return 2
    gates, seen, failed = {m: Gate(m) for m in FREE}, {}, {}
    lanes = [None] if a.offline else [Paced(*FREE, gates), Paced(*reversed(FREE), gates)]
    started, stop = time.monotonic(), threading.Event()

    def lane(i: int) -> None:
        for path in files[i::len(lanes)]:
            if stop.is_set():
                return
            try:
                r = one(path, a.out, lanes[i], seen)
                print(f"{path.stem} {r['symbol']:<11} {r['status']:<10} {r['revision']} {r['model']['answered'] or 'rules'}{' (stored answer)' if r['model']['reused'] else ''} kept {len(r['commentary']['accepted'])} refused {len(r['commentary']['rejected'])}"
                      f" cross-check {r['cross_check']['matches']}/{r['cross_check']['repeated']}", flush=True)
            except NotFree as e:
                stop.set()
                failed[path.stem] = str(e)
                print("Stopped:", e)
            except Exception as e:  # noqa: BLE001 — one report's fault does not stop the others; it is named in the batch
                failed[path.stem] = f"{type(e).__name__}: {e}"[:400]
                print(path.stem, "FAILED", failed[path.stem], flush=True)

    with ThreadPoolExecutor(len(lanes)) as pool:
        list(pool.map(lane, range(len(lanes))))
    if not a.no_draw:
        asyncio.run(draw([a.out / i / r["revision"] for i, r in sorted(seen.items()) if not r.get("pdf")]))
    done = {i: _read(a.out / i / r["revision"] / "manifest.json") for i, r in sorted(seen.items())}
    run = {"at": datetime.now(timezone.utc).isoformat(), "asked for": len(files), "offline": a.offline, "seconds": round(time.monotonic() - started), "versions": VERSIONS, "failed": failed,
           "calls": {g.model: {"calls": g.calls, "waits": g.waits, "limits": g.limits, "day's limit reached": bool(g.gone)} for g in gates.values()}}
    batch = a.out / "batch.json"
    before = _read(batch) if batch.exists() else {"runs": [], "reports": {}}
    reports = before["reports"] | {i: {"symbol": m["symbol"], "status": m["status"], "revision": m["revision"], "model": m["model"]["answered"], "scores the same": m["scores"]["same"], "refused": len(m["commentary"]["rejected"]),
                                       "discrepancies": m["cross_check"]["discrepancies"], "pages": (m.get("pdf") or {}).get("pages"), "layout faults": (m.get("pdf") or {}).get("faults")} for i, m in done.items()}
    _write(batch, {"runs": [*before["runs"], run], "reports": dict(sorted(reports.items()))})
    left = [i for i, m in done.items() if m["status"] != "COMPLETE"]
    print(f"{len(done) - len(left)} complete, {len(left)} incomplete, {len(failed)} failed of {len(files)} in {run['seconds']} s; calls {({m: g.calls for m, g in gates.items()})}")
    return 1 if failed or left else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
