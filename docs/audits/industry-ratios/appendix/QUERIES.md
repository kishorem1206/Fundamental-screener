# Queries behind the database figures

All ran on production on 23 Dec 2026 as `BEGIN TRANSACTION READ ONLY; …; COMMIT;`. `L` below stands for
`fa_metric_data_points`. An annual period is one matching `^[0-9]{4}-`.

**Active stocks and classification** (2,624; 188 named basic industries; 9 null, 1 blank)
```sql
select count(*), count(distinct basic_industry) filter (where btrim(basic_industry) <> ''),
       count(*) filter (where basic_industry is null), count(*) filter (where btrim(basic_industry) = '')
from stocks where coalesce(is_active, true);
```

**Ledger size** (2,613 companies; 2,609 with annual or TTM sales)
```sql
select count(distinct company_id), count(distinct company_id) filter (where metric_key = 'pnl_sales') from L;
```

**Coverage per ratio input or KPI** (the company counts in brackets across the documents)
```sql
select metric_key, count(distinct company_id), string_agg(distinct coalesce(statement_type, '-'), ',')
from L group by 1;   -- run in two parts, filtered by key pattern
```

**Consolidated against standalone recency** (394 with no consolidated; 167 consolidated older; 2,045 same; 1 newer)
```sql
with l as (select company_id, statement_type, max(period) p from L
           where metric_key = 'pnl_sales' and period ~ '^[0-9]{4}-' group by 1, 2),
c as (select s.p sp, k.p cp from l s left join l k on k.company_id = s.company_id and k.statement_type = 'CONSOLIDATED'
      where s.statement_type = 'STANDALONE')
select count(*) filter (where cp is null), count(*) filter (where cp < sp),
       count(*) filter (where cp = sp), count(*) filter (where cp > sp) from c;
```

**FY-end month of the latest annual statement** (March 2,583; December 21; June 2; September 2)
```sql
with l as (select company_id, max(period) p from L
           where metric_key = 'pnl_sales' and period ~ '^[0-9]{4}-' group by 1)
select substr(p, 6, 2), count(*) from l group by 1;
```

**Peer counts per basic industry** (companies whose latest annual sales are for 2026-03-31, per basis; rolled up to
models with the provisional route in BUSINESS_MODEL_CLASSIFICATION_AUDIT §3)
```sql
with l as (select company_id, statement_type, max(period) p from L
           where metric_key = 'pnl_sales' and period ~ '^[0-9]{4}-' group by 1, 2),
cur as (select company_id, bool_or(statement_type = 'CONSOLIDATED' and p = '2026-03-31') c26,
               bool_or(statement_type = 'STANDALONE' and p = '2026-03-31') s26 from l group by 1)
select coalesce(s.basic_industry, '(none)'), count(*), count(*) filter (where c26), count(*) filter (where s26)
from stocks s left join cur on cur.company_id = s.id where coalesce(s.is_active, true) group by 1;
```

**ROCE and margin checks** (n 1,878; closing 518; average 1,003; median gap 0.45; P90 3.09; OPM match 1,758; OPM −
EBIT margin median 3.04). Consolidated values for 2026-03-31 and 2025-03-31, one row per company:
- EBIT = `pnl_operating_profit` + `pnl_other_income` − `pnl_depreciation`;
- capital employed = `equity_capital` + `reserves` + `borrowings` (missing borrowings counted as 0);
- compared with `bs_ratio_roce_percent`, on closing and on average capital, within 0.5 points;
- OPM compared with `pnl_operating_profit` ÷ `pnl_sales`; EBIT margin = (`pnl_operating_profit` − `pnl_depreciation`) ÷ `pnl_sales`.

**Page examples:** the 38 Indian symbols joined to `stocks.symbol`.
