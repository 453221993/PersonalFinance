from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, extract
from datetime import date, datetime, time
from calendar import monthrange
from app import models, schemas
from app.database import get_db
from app.dependencies import get_current_user
from app.services.trade_calendar import is_trading_day, last_trading_day

router = APIRouter(prefix="/profits", tags=["profits"])

@router.get("/calendar")
def profit_calendar(year: int, month: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    start = date(year, month, 1)
    _, days_in_month = monthrange(year, month)
    end = date(year, month, days_in_month)

    profits = db.query(models.DailyProfit).filter(
        models.DailyProfit.user_id == current_user.id,
        models.DailyProfit.date >= start,
        models.DailyProfit.date <= end
    ).all()

    profit_map = {p.date: p for p in profits}
    result = []
    for day in range(1, days_in_month + 1):
        d = date(year, month, day)
        p = profit_map.get(d)
        result.append(schemas.CalendarDay(
            date=d,
            profit=p.total_profit if p else None,
            is_trading_day=d.weekday() < 5
        ))
    return result

@router.get("/summary")
def profit_summary(type: str, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    if type == "month":
        rows = db.query(
            func.strftime("%Y-%m", models.DailyProfit.date).label("period"),
            func.sum(models.DailyProfit.total_profit).label("total_profit"),
            func.avg(models.DailyProfit.total_asset).label("total_asset")
        ).filter(
            models.DailyProfit.user_id == current_user.id
        ).group_by("period").order_by("period").all()
    elif type == "year":
        rows = db.query(
            func.strftime("%Y", models.DailyProfit.date).label("period"),
            func.sum(models.DailyProfit.total_profit).label("total_profit"),
            func.avg(models.DailyProfit.total_asset).label("total_asset")
        ).filter(
            models.DailyProfit.user_id == current_user.id
        ).group_by("period").order_by("period").all()
    else:
        return []
    return [schemas.ProfitSummary(period=r.period, total_profit=r.total_profit or 0, total_asset=r.total_asset or 0) for r in rows]

@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    today = date.today()
    today_profit = db.query(models.DailyProfit).filter(
        models.DailyProfit.user_id == current_user.id,
        models.DailyProfit.date == today
    ).first()

    holdings = db.query(models.Holding).filter(models.Holding.user_id == current_user.id).all()
    total_asset = 0.0
    for h in holdings:
        nav = h.fund.estimate_nav or h.fund.latest_nav if h.fund else None
        if nav:
            total_asset += h.shares * nav

    return schemas.DashboardStats(
        total_profit_today=today_profit.total_profit if today_profit else 0,
        total_asset=total_asset,
        holding_count=len(holdings)
    )

@router.get("/intraday")
def intraday(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """聚合用户所有持仓的当日总资产分时走势"""
    target_date = date.today()
    if not is_trading_day(target_date):
        target_date = last_trading_day(target_date)
    prev_date = last_trading_day(target_date)

    holdings = db.query(models.Holding).filter(models.Holding.user_id == current_user.id).all()
    if not holdings:
        return {
            "date": target_date.isoformat(),
            "baseline_asset": 0.0,
            "current_asset": 0.0,
            "total_profit_today": 0.0,
            "data": []
        }

    fund_codes = list({h.fund_code for h in holdings})

    # 每只基金的昨日收盘净值（基线）
    baseline_map = {}
    prev_navs = db.query(models.DailyNetValue).filter(
        models.DailyNetValue.fund_code.in_(fund_codes),
        models.DailyNetValue.date == prev_date
    ).all()
    for n in prev_navs:
        baseline_map[n.fund_code] = n.nav
    # 没有昨日确认净值的基金，回退到 fund.latest_nav
    missing = [c for c in fund_codes if c not in baseline_map]
    if missing:
        funds = db.query(models.Fund).filter(models.Fund.code.in_(missing)).all()
        for f in funds:
            if f.latest_nav is not None:
                baseline_map[f.code] = f.latest_nav

    # 当日盘中估值快照
    start = datetime.combine(target_date, time.min)
    end = datetime.combine(target_date, time(23, 59, 59))
    snapshots = db.query(models.FundEstimateSnapshot).filter(
        models.FundEstimateSnapshot.fund_code.in_(fund_codes),
        models.FundEstimateSnapshot.snapshot_time >= start,
        models.FundEstimateSnapshot.snapshot_time <= end
    ).order_by(models.FundEstimateSnapshot.snapshot_time).all()

    fund_snaps: dict[str, list] = {c: [] for c in fund_codes}
    for s in snapshots:
        if s.fund_code in fund_snaps:
            fund_snaps[s.fund_code].append(s)

    # 时间网格：所有快照时间的并集，按"分钟"分桶以避免不同基金抓取秒级偏差
    time_set = set()
    for snaps in fund_snaps.values():
        for s in snaps:
            time_set.add(s.snapshot_time.replace(second=0, microsecond=0))
    timeline = sorted(time_set)

    # 每只基金沿时间网格推进，缺失值沿用上一已知值，初始为 baseline
    fund_idx = {c: 0 for c in fund_codes}
    fund_current = {c: baseline_map.get(c, 0.0) for c in fund_codes}

    data = []
    for t in timeline:
        for c, snaps in fund_snaps.items():
            while fund_idx[c] < len(snaps) and snaps[fund_idx[c]].snapshot_time.replace(second=0, microsecond=0) <= t:
                fund_current[c] = snaps[fund_idx[c]].estimate_nav
                fund_idx[c] += 1
        asset = sum(h.shares * fund_current.get(h.fund_code, 0.0) for h in holdings)
        data.append({"time": t.strftime("%H:%M"), "asset": round(asset, 2)})

    baseline_asset = sum(h.shares * baseline_map.get(h.fund_code, 0.0) for h in holdings)
    current_asset = data[-1]["asset"] if data else baseline_asset

    return {
        "date": target_date.isoformat(),
        "baseline_asset": round(baseline_asset, 2),
        "current_asset": round(current_asset, 2),
        "total_profit_today": round(current_asset - baseline_asset, 2),
        "data": data
    }
