-- Clean names and types for the daily generation-by-fuel data.
-- Negative values are real: plants (e.g. batteries charging) can use more
-- power than they make in a day.
select
    period          as date_local,
    respondent      as region_code,
    category        as fuel_code,
    category_name   as fuel_name,
    value           as generation_mwh
from {{ source('eia', 'eia_fuel_daily') }}
