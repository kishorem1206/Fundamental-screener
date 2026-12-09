"""Daylight phase 12: the assistant's structured answers (blocks, steps) and how they are stored with a message."""
import time

from app.agents.assistant import blocks
from app.routes.technical import chat


def test_meta_round_trips_and_never_reaches_the_page_or_model():
    meta = {"blocks": [{"type": "readings", "symbol": "TCS", "rows": []}], "steps": [{"tool": "stock_summary", "label": "x", "ms": 5, "ok": True}], "actions": [], "ms": 900}
    stored = chat._pack("TCS looks steady.", meta)
    text, back = chat._unpack(stored)
    assert text == "TCS looks steady." and back == meta
    shown = chat._shown({"role": "assistant", "content": stored})
    assert shown["content"] == "TCS looks steady." and shown["blocks"] == meta["blocks"] and shown["ms"] == 900
    # old messages (no trailer) and user text that happens to end with "-->" stay as they are
    assert chat._unpack("plain answer") == ("plain answer", {})
    assert chat._unpack("arrow -->") == ("arrow -->", {})


def test_sources_come_last_and_keep_the_newest_date():
    turn: dict = {}
    blocks.table(turn, "Top", ["A"], [{"symbol": "X", "company": "X Ltd", "cells": ["1"]}] * 12, 12, {"section": "canslim"})
    blocks._source(turn, "canslim", "2026-12-01")
    blocks._source(turn, "canslim", "2026-11-01")
    out = blocks.finish(turn)
    assert [b["type"] for b in out] == ["table", "sources"]
    assert len(out[0]["rows"]) == 10                      # a scan block is the top 10; the page shows the rest
    assert out[-1]["items"] == [{"section": "canslim", "page": "CANSLIM", "as_of": "2026-12-01", "symbol": None}]


def test_a_step_records_the_tool_its_label_and_time():
    turn: dict = {}
    s = blocks.step(turn, "macd_scan", time.monotonic() - 0.25, True)
    assert s["label"] == "Ran the MACD scanner" and s["ok"] and 200 <= s["ms"] <= 2000 and turn["steps"] == [s]


def test_a_scan_that_filters_nothing_is_refused(monkeypatch):
    """"Technicals of Petronet" once ran as a market-wide screen (RSI < 100, 2616 of 2618): refused, pointing to stock_summary."""
    from app.agents.assistant import tools
    monkeypatch.setattr(tools.LLMChatAgent, "screen", lambda self, req, uni: "**Screen Results**\\n2616 stocks matched out of 2618 screened\\n- 1. 20MICRONS")
    turn: dict = {"actions": [], "blocks": []}
    out = tools.technical_scan(None, turn, "technicals of Petronet")
    assert "stock_summary" in out["error"] and turn["blocks"] == []
    monkeypatch.setattr(tools.LLMChatAgent, "screen", lambda self, req, uni: "**Screen Results**\\n12 stocks matched out of 2618 screened")
    monkeypatch.setattr(tools, "_stamp_prices", lambda db, turn, universe: None)
    assert tools.technical_scan(None, turn, "RSI below 30")["shown_to_user"]


def test_the_tools_send_one_stocks_technicals_to_stock_summary():
    from app.agents.assistant import tools
    desc = {s["function"]["name"]: s["function"]["description"] for s in tools.SCHEMAS}
    assert "technicals" in desc["stock_summary"] and "Never for one named stock" in desc["technical_scan"]
