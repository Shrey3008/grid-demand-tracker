-- A day's peak demand can never be lower than its minimum demand.
-- The test fails if this query returns any rows.
select *
from {{ ref('fct_daily_demand') }}
where peak_demand_mw < min_demand_mw
