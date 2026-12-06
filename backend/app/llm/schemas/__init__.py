"""Pydantic models for structured Claude output (app/llm/client.py::ask(output=...)).

Every field is required and nullable rather than optional with a default: the model must state each one,
using null when the source doesn't say, instead of silently leaving it out.
"""
