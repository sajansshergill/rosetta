-- gross - returns = net to the cent at week/store/channel grain
select
  n.week_start, n.store_id, n.channel_id,
  n.gross_sales, n.returns, n.net_sales,
  round(n.gross_sales - n.returns - n.net_sales, 2) as delta
from {{ ref('mart_net_sales') }} n
where abs(round(n.gross_sales - n.returns - n.net_sales, 2)) > 0.001
