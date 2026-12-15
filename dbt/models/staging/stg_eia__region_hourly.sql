-- Clean names and types for the hourly region data.
-- One row per region, per UTC hour, per metric (demand, forecast, ...).
select
    period                                    as period_utc,
    (period at time zone 'America/New_York')  as period_local,
    respondent                                as region_code,
    category                                  as metric_code,
    category_name                             as metric_name,
    value                                     as value_mwh
from {{ source('eia', 'eia_region_hourly') }}
