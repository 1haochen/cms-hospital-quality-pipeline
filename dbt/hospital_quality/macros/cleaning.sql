{#
  Cleaning helpers for CMS text columns. CMS writes missing values as words
  ("Not Available", "Not Applicable", ...), so every raw column is text.
#}

{# Turn CMS "missing" words and empty strings into NULL. #}
{% macro clean_text(column) -%}
    case
        when trim({{ column }}) in ('', 'Not Available', 'Not Applicable', 'N/A', 'Number of Cases Too Small')
            then null
        else trim({{ column }})
    end
{%- endmacro %}

{# Text -> number; anything non-numeric becomes NULL. #}
{% macro to_number(column) -%}
    try_cast({{ clean_text(column) }} as double)
{%- endmacro %}

{# Text -> integer; anything non-numeric becomes NULL. #}
{% macro to_int(column) -%}
    try_cast({{ clean_text(column) }} as integer)
{%- endmacro %}

{# 'MM/DD/YYYY' text -> date. Warehouse-specific, so it dispatches per adapter. #}
{% macro parse_us_date(column) -%}
    {{ return(adapter.dispatch('parse_us_date')(column)) }}
{%- endmacro %}

{% macro default__parse_us_date(column) -%}
    try_to_date({{ column }}, 'MM/DD/YYYY')
{%- endmacro %}

{% macro duckdb__parse_us_date(column) -%}
    cast(try_strptime({{ column }}, '%m/%d/%Y') as date)
{%- endmacro %}
