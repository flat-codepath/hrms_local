from django import template
from datetime import date

register = template.Library()

@register.filter
def date_to_month_name(month_num_str):
    """Converts a month number (string or int) to a full month name."""
    try:
        month_num = int(month_num_str)
        return date(2000, month_num, 1).strftime('%B')
    except (ValueError, IndexError):
        return month_num_str
    

@register.filter
def split(value, delimiter=","):
    return value.split(delimiter)