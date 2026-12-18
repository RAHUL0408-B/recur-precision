"""Pure calendar helpers (proleptic Gregorian, years 1..9999)."""
import calendar
import datetime as dt

MIN_YEAR = 1
MAX_YEAR = 9999


def is_leap(year):
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def days_in_month(year, month):
    return calendar.monthrange(year, month)[1]


def days_in_year(year):
    return 366 if is_leap(year) else 365


def _jan1_ordinal(year):
    """Proleptic Gregorian ordinal of 1 January; valid for ANY integer year
    (date objects would overflow at the ends of the supported range)."""
    y = year - 1
    return 365 * y + y // 4 - y // 100 + y // 400 + 1


def _week1_start(year, wkst):
    """Ordinal of the first day of week 1 of `year`: the first week
    (starting on wkst) that holds at least four days of that year."""
    jan1 = _jan1_ordinal(year)
    offset = ((jan1 - 1) % 7 - wkst) % 7  # ordinal 1 is a Monday
    return jan1 - offset if offset <= 3 else jan1 + 7 - offset


def weeks_in_year(year, wkst):
    """Number of weeks (52 or 53) in the week-numbering year `year`."""
    return (_week1_start(year + 1, wkst) - _week1_start(year, wkst)) // 7


def week_info(day, wkst):
    """Return (week_year, week_number, weeks_in_that_year) for `day`."""
    o = day.toordinal()
    year = day.year
    if o >= _week1_start(year + 1, wkst):
        year += 1
    elif o < _week1_start(year, wkst):
        year -= 1
    number = (o - _week1_start(year, wkst)) // 7 + 1
    return year, number, weeks_in_year(year, wkst)


def position_in_month(day):
    """(+n, -n) ordinal of this weekday within its month."""
    dim = days_in_month(day.year, day.month)
    return (day.day - 1) // 7 + 1, -((dim - day.day) // 7 + 1)


def position_in_year(day):
    yday = day.timetuple().tm_yday
    diy = days_in_year(day.year)
    return (yday - 1) // 7 + 1, -((diy - yday) // 7 + 1)


def year_day_numbers(day):
    """(+n, -n) day-of-year numbers of `day`."""
    yday = day.timetuple().tm_yday
    return yday, yday - days_in_year(day.year) - 1
