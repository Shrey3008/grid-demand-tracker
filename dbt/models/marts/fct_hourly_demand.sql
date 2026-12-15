-- One row per region per hour: actual demand next to the utility's own
-- day-ahead forecast, so we can measure how good the forecast was.
with pivoted as (
    select
        region_code,
        period_utc,
        max(period_local)                                        as period_local,
        max(case when metric_code = 'D'  then value_mwh end)     as demand_mwh,
        -- EIA sometimes stores a missing forecast as 0 (e.g. Duke Progress
        -- East, Jan-Feb 2026). A real forecast is never 0, so treat it as missing.
        max(case when metric_code = 'DF' and value_mwh > 0 then value_mwh end) as forecast_mwh,
        bool_or(metric_code = 'DF' and value_mwh <= 0)          as had_zero_forecast,
        max(case when metric_code = 'NG' then value_mwh end)     as net_generation_mwh,
        max(case when metric_code = 'TI' then value_mwh end)     as interchange_mwh
    from {{ ref('stg_eia__region_hourly') }}
    group by region_code, period_utc
)

select
    region_code || '_' || to_char(period_utc at time zone 'UTC', 'YYYYMMDDHH24') as hour_key,
    region_code,
    period_utc,
    period_local,
    period_local::date                          as date_local,
    extract(hour from period_local)::int        as hour_local,
    demand_mwh,
    forecast_mwh,
    net_generation_mwh,
    interchange_mwh,
    forecast_mwh - demand_mwh                   as forecast_error_mwh,
    case
        when demand_mwh > 0 and forecast_mwh is not null
        then round(abs(forecast_mwh - demand_mwh) / demand_mwh * 100, 2)
    end                                         as abs_pct_error,
    -- EIA-930 data occasionally has bad readings (zero or missing demand).
    (demand_mwh is null or demand_mwh <= 0)     as is_missing_demand,
    coalesce(had_zero_forecast, false)          as had_zero_forecast
from pivoted
