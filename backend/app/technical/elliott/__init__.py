"""Elliott Wave + Fibonacci engine (plan E1–E6, approved 11 Dec 2026; design in docs/specs/elliott_wave_design.md).

Strict screening accepts a single complete five or continuous 5+3 cycle with one
observed child degree. Only eligible counts receive guideline scores. The older
exploratory templates remain available for historical comparisons.

  strict.py    wick and child evidence, impulse and correction rules, eligibility
  settings.py  every ratio, tolerance and threshold, with its source
  swings.py    ATR-relative zigzag on completed candles; confirmed pivots never move, the open leg is provisional
  momentum.py  Elliott Wave Oscillator (SMA5 − SMA35 of the median price), EWO and volume per wave
  rules.py     the hard rules, each returning the numbers it checked
  counts.py    candidate counts that end at the latest swing, guideline fit, primary / alternates / rejected
  fib.py       Fibonacci relationships per setup, confluence zones, projections, invalidation levels
  status.py    where price stands against the zone, in % and ATR
  engine.py    analyse(candles, tf) and analyse_arrays(...) for the chart patterns
  inspect.py   read-only command line: python -m app.technical.elliott.inspect SYMBOL --tf 1W

Research display only: zones and projections are reference levels, not targets or stops. This package feeds no score,
gate, Combined rank or decision.
"""
