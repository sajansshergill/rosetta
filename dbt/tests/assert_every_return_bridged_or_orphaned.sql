-- every refund is either bridged or explicitly orphaned
select r.refund_id
from {{ ref('fct_returns') }} r
where r.order_line_id is null and r.is_orphan = false
