"""Version shared by stored scan readers without loading the wave engine."""
VERSION = "strict-1"
CURRENT = f"reading->>'profile' = '{VERSION}'"

_NONE = {"NO_COUNT": "no count passes the rules", "DEVELOPING": "a count is developing, and is not complete yet", "REVIEW": "the counts that fit disagree, so none is named"}


def why_none(status: str) -> str:
    """Why a scanned stock has no verified count on a timeframe, in the reader's words."""
    return _NONE.get(status, "there is too little price history")
