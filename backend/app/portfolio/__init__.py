"""Portfolio — framework sections 12 (comparison with what is owned), 13
(position sizing in portfolio context) and 14 (asset allocation).

Every person has their own holdings. They come from that person's own Kite
Connect app (`kite_connect.py`, read only, the day's session kept sealed by
`connections.py`), their Dhan / Upstox / Groww token (`brokers.py`), a holdings
CSV, or are entered by hand (gold, debt, cash, international, property). Their
executed trades (`tradebook.py`) feed the trade analytics.
"""
