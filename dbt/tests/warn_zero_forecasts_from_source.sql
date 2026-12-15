-- Reports hours where EIA published a forecast of 0 (a missing value in
-- disguise). The model already treats these as missing; this warning keeps
-- them visible every run instead of hiding the source problem.
{{ config(severity = 'warn') }}
select region_code, period_local
from {{ ref('fct_hourly_demand') }}
where had_zero_forecast
