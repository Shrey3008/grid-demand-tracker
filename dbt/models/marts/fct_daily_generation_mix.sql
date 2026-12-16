-- One row per region, per day, per fuel: how much power each source made
-- and its share of that day's total generation.
-- Storage (pumped hydro, batteries) is its own group: EIA reports it as net
-- output, which is usually negative because pumping/charging uses more power
-- than is later released. Negative values never count toward the day total.
with fuel as (
    select * from {{ ref('stg_eia__fuel_daily') }}
),

with_totals as (
    select
        fuel.*,
        sum(greatest(generation_mwh, 0)) over (partition by region_code, date_local) as day_total_mwh
    from fuel
)

select
    region_code || '_' || to_char(date_local, 'YYYYMMDD') || '_' || fuel_code as mix_key,
    region_code,
    date_local,
    fuel_code,
    fuel_name,
    case
        when fuel_code in ('SUN', 'WND', 'WAT', 'SNB', 'WNB', 'GEO') then 'Renewable'
        when fuel_code = 'NUC' then 'Nuclear'
        when fuel_code in ('NG', 'COL', 'OIL') then 'Fossil'
        when fuel_code in ('PS', 'BAT') then 'Storage'
        else 'Other'
    end                                     as fuel_group,
    generation_mwh,
    case
        when day_total_mwh > 0
        then round(greatest(generation_mwh, 0) / day_total_mwh * 100, 2)
    end                                     as share_pct
from with_totals
