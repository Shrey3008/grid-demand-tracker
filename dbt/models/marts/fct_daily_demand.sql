-- One row per region per local (Eastern) day.
with hourly as (
    select * from {{ ref('fct_hourly_demand') }}
    where not is_missing_demand
),

daily as (
    select
        region_code,
        date_local,
        count(*)                        as hours_reported,
        sum(demand_mwh)                 as total_demand_mwh,
        max(demand_mwh)                 as peak_demand_mw,
        min(demand_mwh)                 as min_demand_mw,
        sum(forecast_mwh)               as total_forecast_mwh,
        round(avg(abs_pct_error), 2)    as mape_pct
    from hourly
    group by region_code, date_local
)

select
    daily.region_code || '_' || to_char(daily.date_local, 'YYYYMMDD') as day_key,
    daily.*,
    daily.hours_reported >= 23                             as is_complete_day,
    -- Same weekday one year earlier (364 days), for year-over-year growth.
    lag_year.total_demand_mwh                              as total_demand_mwh_last_year,
    case
        when lag_year.total_demand_mwh > 0
        then round((daily.total_demand_mwh - lag_year.total_demand_mwh)
                   / lag_year.total_demand_mwh * 100, 2)
    end                                                    as yoy_change_pct
from daily
left join daily as lag_year
    on  lag_year.region_code = daily.region_code
    and lag_year.date_local  = daily.date_local - 364
