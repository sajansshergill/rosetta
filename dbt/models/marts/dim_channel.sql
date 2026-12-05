select
  channel_id,
  channel_name,
  channel_group
from {{ ref('channels') }}
