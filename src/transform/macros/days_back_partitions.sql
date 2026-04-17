{% macro days_back_partitions(days) %}
    {%- set partitions = [] -%}
    {%- for i in range(days + 1) -%}
        {%- do partitions.append(
            'timestamp_sub(timestamp_trunc(current_timestamp, day), interval ' ~ i ~ ' day)'
        ) -%}
    {%- endfor -%}
    {{ return(partitions) }}
{% endmacro %}
