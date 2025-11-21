from django import template
from datetime import date
from num2words import num2words
import calendar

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


@register.filter
def number_to_words(value):
    try:
        return num2words(value, lang='en_IN').replace(',', '') 
    except:
        return value
    

@register.filter
def number_to_month_name(value):
    try:
        return calendar.month_name[value]
    except:
         return value