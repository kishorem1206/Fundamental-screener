"""Both themes read the same colour tokens from frontend/src/index.css. A token missing from
either theme fails silently: the text falls back to white, or the surface goes clear."""
import re
from pathlib import Path

ROOT = Path(__file__).parents[3] / "frontend/src"
REPORT = ROOT / "pages/full-analysis/report"
_LOCAL = {"--accent", "--surface-2", "--pct", "--header-h", "--from", "--to", "--travel"}  # set inline (the last three by TableScroll.tsx) or read with a fallback


def _blocks() -> tuple[dict[str, str], dict[str, str]]:
    css = re.sub(r"/\*.*?\*/", "", (ROOT / "index.css").read_text(), flags=re.S)
    read = lambda selector: dict(pair for body in re.findall(re.escape(selector) + r"\s*\{(.*?)\n\}", css, re.S)
                                 for pair in re.findall(r"(--[\w-]+):\s*(.*?);", body, re.S))
    return read(":root"), read('[data-theme="light"]')


TRADING = "daylight/trading.css"


def test_no_token_refers_to_itself():
    dark, light = _blocks()
    for tokens in (dark, light):
        assert not [k for k, v in tokens.items() if f"var({k})" in v]


def test_every_light_token_has_a_dark_value():
    dark, light = _blocks()
    assert not set(light) - set(dark)


def test_every_token_a_page_reads_exists_in_dark():
    dark, _ = _blocks()
    tailwind = {f"--tw-{n}-{s}" for n in ("gray", "blue", "red", "green", "yellow", "emerald", "purple", "violet", "amber", "orange", "teal", "sky", "indigo", "rose", "cyan", "pink", "slate")
                for s in (50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950)}
    technical = set(re.findall(r"(--[\w-]+):", (ROOT / "pages/technical/technical.css").read_text()))
    technical |= _portfolio()[0].keys()
    # the Daylight theme's tokens (daylight/theme.css sets both themes' values under html.daylight)
    for css in ("daylight/theme.css", "daylight/daylight.css"):
        technical |= set(re.findall(r"(--[\w-]+):", (ROOT / css).read_text()))
    technical |= _fno()[0].keys() | _fno_inline()
    # the printed report has one look in both themes: its tokens are set in its own style file and hold only inside the report
    report = set(re.findall(r"(--er-[\w-]+):", (REPORT / "styles.ts").read_text()))
    inside = lambda path: path.name == "EditorialReport.tsx" or path.parent == REPORT
    trading = set(re.findall(r"(--[\w-]+):", (ROOT / TRADING).read_text()))          # for that file alone; the next test keeps them in it
    used = {v: path.name for path in ROOT.rglob("*") if path.suffix in (".tsx", ".ts", ".css")
            for v in re.findall(r"var\((--[\w-]+)(?![\w-]|\s*,|\$)", path.read_text()) if not (inside(path) and v in report) and not (path == ROOT / TRADING and v in trading)}   # var(--x, fallback): the fallback is checked instead; --s${n} is built at run time
    assert not {k: f for k, f in used.items() if k not in dark and k not in tailwind and k not in technical and k not in _LOCAL}


def test_the_trading_sides_own_tokens_stay_in_its_file():
    """daylight/trading.css sets its measures under data-side="trading", so on the other sides they do not exist: any other file reads
    them with a fallback. The colours among them have a value for the dark theme too."""
    css = (ROOT / TRADING).read_text()
    known = _blocks()[0].keys() | {t for f in ("daylight/theme.css", "daylight/daylight.css") for t in re.findall(r"(--[\w-]+):", (ROOT / f).read_text())}
    own = {t for t in re.findall(r"(--[\w-]+):", css) if not t.startswith("--tw-")} - known
    assert own
    elsewhere = {(path.name, v) for path in ROOT.rglob("*") if path.suffix in (".tsx", ".ts", ".css") and path != ROOT / TRADING
                 for v in re.findall(r"var\((--[\w-]+)(?![\w-]|\s*,|\$)", path.read_text()) if v in own}
    assert not elsewhere
    dark = "".join(re.findall(r'html\[data-side="trading"\]:not\(\[data-theme="light"\]\) \{([^}]*)\}', css))
    assert "--border:" in dark and "--hair:" in dark


def _portfolio() -> tuple[dict[str, str], dict[str, str]]:
    """The portfolio area's own tokens (frontend/src/pages/portfolio/pf.css): dark on .pf-root, light under the light theme."""
    css = re.sub(r"/\*.*?\*/", "", (ROOT / "pages/portfolio/pf.css").read_text(), flags=re.S)
    read = lambda selector: dict(re.findall(r"(--[\w-]+):\s*([^;]+);", "".join(re.findall(re.escape(selector) + r"\s*\{(.*?)\n\}", css, re.S))))  # noqa: E731
    return read(".pf-root"), read('[data-theme="light"] .pf-root')


def test_every_portfolio_colour_has_a_light_value():
    dark, light = _portfolio()
    assert dark and set(dark) == set(light)


def _fno() -> tuple[dict[str, str], dict[str, str]]:
    """The F&O pages' own colours (frontend/src/pages/fno/styles.css): dark on .fno, light under the light theme."""
    css = re.sub(r"/\*.*?\*/", "", (ROOT / "pages/fno/styles.css").read_text(), flags=re.S)
    read = lambda selector: dict(re.findall(r"(--[\w-]+):\s*([^;]+);", "".join(re.findall(r"(?m)^" + re.escape(selector) + r"\s*\{(.*?)\n\}", css, re.S))))  # noqa: E731
    return read(".fno"), read('html[data-theme="light"] .fno')


def _fno_inline() -> set[str]:
    """Names an F&O chart gives one element ('--s': the line's colour), or a rule sets for what is inside it."""
    text = "".join(p.read_text() for p in (ROOT / "pages/fno").glob("*.tsx")) + (ROOT / "pages/fno/styles.css").read_text()
    return set(re.findall(r"['\"](--[\w-]+)['\"]\s*(?:as string)?\]?:", text)) | set(re.findall(r"[{;]\s*(--[\w-]+):", text))


def test_every_f_and_o_colour_has_a_light_value():
    dark, light = _fno()
    assert dark and set(dark) == set(light)
