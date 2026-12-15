-- The grid regions we track, from seeds/regions.csv.
select * from {{ ref('regions') }}
