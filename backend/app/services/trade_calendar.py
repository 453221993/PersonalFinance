from datetime import date, datetime, timedelta

# 2025-2026 法定节假日（周末除外），维护一个简单列表即可
HOLIDAYS = {
    date(2025, 1, 1),   # 元旦
    date(2025, 1, 28), date(2025, 1, 29), date(2025, 1, 30),
    date(2025, 1, 31), date(2025, 2, 1), date(2025, 2, 2), date(2025, 2, 3), date(2025, 2, 4),  # 春节
    date(2025, 4, 4), date(2025, 4, 5), date(2025, 4, 6),  # 清明
    date(2025, 5, 1), date(2025, 5, 2), date(2025, 5, 3), date(2025, 5, 4), date(2025, 5, 5),  # 劳动节
    date(2025, 5, 31), date(2025, 6, 1), date(2025, 6, 2),  # 端午
    date(2025, 10, 1), date(2025, 10, 2), date(2025, 10, 3),
    date(2025, 10, 4), date(2025, 10, 5), date(2025, 10, 6), date(2025, 10, 7), date(2025, 10, 8),  # 国庆
    date(2026, 1, 1),   # 元旦
    date(2026, 2, 17), date(2026, 2, 18), date(2026, 2, 19),
    date(2026, 2, 20), date(2026, 2, 21), date(2026, 2, 22), date(2026, 2, 23), date(2026, 2, 24),  # 春节
    date(2026, 4, 4), date(2026, 4, 5), date(2026, 4, 6),  # 清明
    date(2026, 5, 1), date(2026, 5, 2), date(2026, 5, 3), date(2026, 5, 4), date(2026, 5, 5),  # 劳动节
    date(2026, 6, 19), date(2026, 6, 20), date(2026, 6, 21),  # 端午
    date(2026, 10, 1), date(2026, 10, 2), date(2026, 10, 3),
    date(2026, 10, 4), date(2026, 10, 5), date(2026, 10, 6), date(2026, 10, 7), date(2026, 10, 8),  # 国庆
}

def is_trading_day(d: date = None) -> bool:
    """判断是否为交易日"""
    d = d or date.today()
    if d.weekday() >= 5:  # 周六日
        return False
    if d in HOLIDAYS:
        return False
    return True

def last_trading_day(d: date = None) -> date:
    """获取上一个交易日"""
    d = d or date.today()
    d -= timedelta(days=1)
    while not is_trading_day(d):
        d -= timedelta(days=1)
    return d

def get_trading_days_in_month(year: int, month: int) -> list:
    """获取某月的所有交易日"""
    days = []
    d = date(year, month, 1)
    while d.month == month:
        if is_trading_day(d):
            days.append(d)
        d += timedelta(days=1)
    return days
