"""Which of two filings of the same figure counts: the one published last, as `facts.FactBook` has always had it.

A company may file its results data twice on one day because the first was in the wrong unit: Coromandel's FY26 file of 7 May 2026,
06:25, is a hundred times too small, and the corrected one came at 09:43. Queries that took the row stored last read whichever the
build happened to save second: goodwill of ₹6 Cr instead of ₹600 Cr, "down ₹279 Cr" in a year it doubled (23 Dec 2026)."""

# for an ORDER BY over bie_facts, after the columns that identify the figure
LATEST_FILED = "(select d.published_at from documents d where d.id = bie_facts.document_id) desc nulls last, created_at desc"
