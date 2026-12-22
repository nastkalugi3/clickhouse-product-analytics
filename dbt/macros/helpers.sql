{# Use the layer name as the database name: staging, marts (not marts_staging). #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ (custom_schema_name or target.schema) | trim }}
{%- endmacro %}

{# Limit an incremental run to the requested days; a full build reads everything. #}
{% macro day_filter(column) -%}
    {%- if var('start_date') and var('end_date') -%}
        {{ column }} BETWEEN toDate('{{ var("start_date") }}') AND toDate('{{ var("end_date") }}')
    {%- else -%}
        1 = 1
    {%- endif -%}
{%- endmacro %}

{# Division that returns 0 for an empty denominator instead of inf or nan. #}
{% macro ratio(numerator, denominator) -%}
    if({{ denominator }} = 0, 0, {{ numerator }} / {{ denominator }})
{%- endmacro %}
