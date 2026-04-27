from datetime import date, datetime
from zoneinfo import ZoneInfo
from sqlalchemy.orm import Session
from app import models
from app.services.fund_data import fetch_fund_data
from app.services.trade_calendar import is_trading_day, last_trading_day

TZ_SH = ZoneInfo("Asia/Shanghai")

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
        nav_date_str = data.get("nav_date")
        nav_date = date.fromisoformat(nav_date_str) if nav_date_str else None
        if nav and nav_date:
            today = date.today()
            # 晚上数据源可能回退到旧值：只有 nav_date >= today 或基金尚无 latest_nav 时才更新
            if nav_date >= today or not fund.latest_nav_date:
                fund.latest_nav = nav
                fund.latest_nav_date = nav_date
            # 写入每日净值历史（按数据源自带日期，防止 QDII 滞后净值被误标为今天）
            existing = db.query(models.DailyNetValue).filter(
                models.DailyNetValue.fund_code == code,
                models.DailyNetValue.date == nav_date
            ).first()
            if not existing:
                db.add(models.DailyNetValue(fund_code=code, date=nav_date, nav=nav))
            elif existing.nav != nav:
                # 覆盖外部接口（如东财 history）可能写入的延迟/错误旧值
                existing.nav = nav
            updated.append(code)
        est = data.get("estimate_nav")
        if est:
            fund.estimate_nav = est
            fund.estimate_time = datetime.strptime(data["estimate_time"], "%Y-%m-%d %H:%M") if data.get("estimate_time") else datetime.now(TZ_SH)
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
            fund = h.fund
            # QDII/滞后净值回退：当天无 DNV 时，用 fund.latest_nav（如果存在）
            if not today_nav and fund and fund.latest_nav is not None and fund.latest_nav_date:
                today_nav = type('obj', (object,), {'nav': fund.latest_nav, 'date': fund.latest_nav_date})()
            if not today_nav:
                continue
            prev_date = last_trading_day(target_date)
            prev_nav = db.query(models.DailyNetValue).filter(
                models.DailyNetValue.fund_code == h.fund_code,
                models.DailyNetValue.date == prev_date
            ).first()
            if not prev_nav and fund and fund.latest_nav is not None:
                prev_nav = type('obj', (object,), {'nav': fund.latest_nav})()
            # 如果 today_nav == prev_nav（如 QDII 连续两天净值相同），找更早的 DNV
            if today_nav and prev_nav and today_nav.nav == prev_nav.nav and fund and fund.latest_nav_date:
                earlier = db.query(models.DailyNetValue).filter(
                    models.DailyNetValue.fund_code == h.fund_code,
                    models.DailyNetValue.date < fund.latest_nav_date
                ).order_by(models.DailyNetValue.date.desc()).first()
                if earlier:
                    prev_nav = earlier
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
    # 收盘后清除盘中估算，防止 stale estimate 干扰次日/夜间显示
    for fund in db.query(models.Fund).all():
        fund.estimate_nav = None
        fund.estimate_time = None
    db.commit()
    calculate_user_daily_profit(db)
