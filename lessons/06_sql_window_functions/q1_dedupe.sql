-- Q1. One row per order_line_id from order_lines (it contains POS retry duplicates).
-- Output: all columns of order_lines, one row per order_line_id, ordered by order_line_id.
-- Replace every ___ then run: python -m lessons.run check 06
select *
from order_lines
qualify row_number() over (partition by order_line_id order by order_line_id) = 1
order by order_line_id