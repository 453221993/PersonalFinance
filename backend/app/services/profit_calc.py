from datetime import date, datetime
from sqlalchemy.orm import Session
from app import models
from app.services.fund_data import fetch_fund_data
from app.services.trade_calendar import is_trading_day, last_trading_day

async def update_fund_navs(db: Session):
    """更新所有持仓基金的最新净值，返回更新的基金代码列表"""
    holdings = db.query(models.Holding).all()
    fund_codes = list(set(h.fund_code for h in holdings))
    updated = []
    for code in fund_codes:
        data = await fetch_fund_data(code)
        if not data:
            continue
        fund = db.query(models.Fund).filter(models.Fund.code == code).first()
        if not fund:
            fund = models.Fund(code=code, name=data.get("name", code))
            db.add(fund)
        nav = data.get("nav")
        if nav:
            fund.latest_nav = nav
            fund.latest_nav_date = date.today()
            # 写入每日净值历史
            existing = db.query(models.DailyNetValue).filter(
                models.DailyNetValue.fund_code == code,
                models.DailyNetValue.date == date.today()
            ).first()
            if not existing:
                db.add(models.DailyNetValue(fund_code=code, date=date.today(), nav=nav))
            updated.append(code)
        est = data.get("estimate_nav")
        if est:
            fund.estimate_nav = est
            fund.estimate_time = datetime.strptime(data["estimate_time"], "%Y-%m-%d %H:%M") if data.get("estimate_time") else datetime.utcnow()
    db.commit()
    return updated

def calculate_user_daily_profit(db: Session, target_date: date = None):
    """为所有用户计算某日收益并记录"""
    target_date = target_date or date.today()
    if not is_trading_day(target_date):
        return

    users = db.query(models.User).all()
    for user in users:
        holdings = db.query(models.Holding).filter(models.Holding.user_id == user.id).all()
        total_profit = 0.0
        total_asset = 0.0
        for h in holdings:
            today_nav = db.query(models.DailyNetValue).filter(
                models.DailyNetValue.fund_code == h.fund_code,
                models.DailyNetValue.date == target_date
            ).first()
            if not today_nav:
                continue
            prev_date = last_trading_day(target_date)
            prev_nav = db.query(models.DailyNetValue).filter(
                models.DailyNetValue.fund_code == h.fund_code,
                models.DailyNetValue.date == prev_date
            ).first()
            if prev_nav:
                total_profit += h.shares * (today_nav.nav - prev_nav.nav)
            total_asset += h.shares * today_nav.nav

        existing = db.query(models.DailyProfit).filter(
            models.DailyProfit.user_id == user.id,
            models.DailyProfit.date == target_date
        ).first()
        if existing:
            existing.total_profit = total_profit
            existing.total_asset = total_asset
        else:
            db.add(models.DailyProfit(
                user_id=user.id,
                date=target_date,
                total_profit=total_profit,
                total_asset=total_asset
            ))
    db.commit()

async def daily_settlement(db: Session):
    """日终结算：抓取净值 + 计算收益"""
    if not is_trading_day():
        return
    await update_fund_navs(db)
    calculate_user_daily_profit(db)
