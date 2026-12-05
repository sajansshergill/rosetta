-- Current status per order from the CDC log.
-- Table available: events(lsn integer, order_id varchar, op varchar, status varchar, event_ts timestamp)
-- Output: order_id, current_status, status_updated_at   (one row per order that still exists)
with latest as (
    select
        order_id,
        op,
        status as current_status,
        event_ts as status_updated_at
    from events
    qualify row_number() over (partition by order_id order by lsn desc) = 1
)

select order_id, current_status, status_updated_at
from latest
where op != 'D'
order by order_id