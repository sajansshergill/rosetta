-- Q2. Daily sales per store and a running (cumulative) total per store, from clean_lines.
-- Output: store_id, order_date, daily_sales, running_total   ordered by store_id, order_date
with daily as (
    -- step 1: aggregate to one row per store per day
    select store_id, order_date, sum(line_amount) as daily_sales
    from clean_lines
    group by store_id, order_date
)

select
    store_id,
    order_date,
    daily_sales,
    -- step 2: window over the daily rows. Restart per store, accumulate by date.
    sum(daily_sales) over (
        partition by store_id
        order by order_date
        rows between unbounded preceding and current row
    ) as running_total
from daily
order by store_id, order_date