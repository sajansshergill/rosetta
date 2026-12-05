-- Alias of staging; staging already picks latest batch per order_line_id (dedupes POS retries).
select * from {{ ref('stg_pos__order_lines') }}
