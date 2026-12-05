-- Catastrophic GL vs net divergence only.
-- Ordinary timing drift (reserve + lag) is owned by the reconciliation engine (GL_DRIFT).
with weekly as (
  select
    n.week_start,
    sum(n.net_sales) as net_sales,
    sum(coalesce(r.recognized_revenue, 0)) as recognized_revenue
  from {{ ref('mart_net_sales') }} n
  left join {{ ref('mart_recognized_revenue') }} r
    using (week_start, store_id, channel_id)
  group by 1
)
select *
from weekly
where abs(net_sales) > 1000
  and abs(recognized_revenue - net_sales) / abs(net_sales) > 2.0
