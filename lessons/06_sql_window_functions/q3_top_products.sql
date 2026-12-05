-- Q3. Top 2 products by revenue in each store (ties share a rank), from clean_lines.
-- Output: store_id, product_id, revenue, rnk   ordered by store_id, rnk, product_id
with revenue as (
    select store_id, product_id, sum(line_amount) as revenue
    from clean_lines
    group by store_id, product_id
)

select
    store_id,
    product_id,
    revenue,
    rank() over (partition by store_id order by revenue desc) as rnk   -- which ranking function lets ties share a rank?
from revenue
qualify rnk <= 2
order by store_id, rnk, product_id