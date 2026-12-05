with latest as (
  {{ latest_batch(source('bronze', 'gl_entries'), ['entry_id']) }}
)
select
  entry_id,
  cast(posting_date as date) as posting_date,
  account,
  {{ money_round('amount') }} as amount,
  store_id,
  channel_id,
  reference_type,
  reference_id,
  memo,
  _batch_id,
  _loaded_at
from latest
