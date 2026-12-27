# Vendored packages

`openscreener` reads Screener.in pages for the app (`app/ingestion/screener_*.py`). MIT licence, by Navaneeth:
https://github.com/Na1neeth/openscreener at commit 49aea53, with one local change that the published package does not have:
`ratios_history()` / `parse_ratios_history()` give every year of the Ratios section instead of only the latest.

It is part of the app: do not delete it or replace it with the version on PyPI.
