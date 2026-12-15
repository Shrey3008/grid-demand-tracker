-- Flags readings far outside what these utilities can physically serve
-- (Duke Carolinas peaks around 20-25 GW). Warn instead of fail: bad
-- readings come from the source, and we want to see them, not stop the run.
{{ config(severity = 'warn') }}
select *
from {{ ref('fct_hourly_demand') }}
where demand_mwh > 40000
