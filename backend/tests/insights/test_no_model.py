"""The Explain panel is written by fixed rules alone (docs/ai-insights/A0B_TRIAL.md)."""
import re
from pathlib import Path

import app.insights as package


def test_nothing_in_the_package_can_reach_a_model():
    model = re.compile(r"^\s*(from|import) .*\b(groq|anthropic|openai|httpx|requests|llm|agents)\b", re.M | re.I)
    assert [path.name for path in Path(package.__file__).parent.rglob("*.py") if model.search(path.read_text())] == []
