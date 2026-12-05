{% macro money_round(expr) -%}
round(cast({{ expr }} as double), 2)
{%- endmacro %}
