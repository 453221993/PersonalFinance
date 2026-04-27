from datetime import date, datetime, time, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import get_current_user
from app.services.fund_data import search_funds, fetch_fund_data, fetch_fund_history
from app.services.trade_calendar import is_trading_day, last_trading_day
from app import models

router = APIRouter(prefix="/funds", tags=["funds"])

@router.get("/search")
async def fund_search(q: str, _=Depends(get_current_user)):
    return await search_funds(q)

@router.get("/{code}/history")
async def fund_history(code: str, days: int = 30, db: Session = Depends(get_db), _=Depends(get_current_user)):
    """获取基金最近N天净值历史，本地无数据时从外部抓取并缓存"""
    end = date.today()
    start = end - timedelta(days=days)

    navs = db.query(models.DailyNetValue).filter(
        models.DailyNetValue.fund_code == code,
        models.DailyNetValue.date >= start,
        models.DailyNetValue.date <= end
    ).order_by(models.DailyNetValue.date).all()

    # 如果本地数据不足，从东方财富抓取并缓存
    expected_start = end - timedelta(days=days)
    need_fetch = len(navs) == 0 or (navs and navs[0].date > expected_start)
    if need_fetch:
        external = await fetch_fund_history(code, days)
        for item in external:
            try:
                d = date.fromisoformat(item["date"])
            except ValueError:
                continue
            # 检查是否已存在
            existing = db.query(models.DailyNetValue).filter(
                models.DailyNetValue.fund_code == code,
                models.DailyNetValue.date == d
            ).first()
            if not existing:
                db.add(models.DailyNetValue(fund_code=code, date=d, nav=item["nav"]))
        if external:
            # 更新基金最新净值
            fund = db.query(models.Fund).filter(models.Fund.code == code).first()
            if not fund:
                data = await fetch_fund_data(code)
                name = data.get("name") if data else code
                fund = models.Fund(code=code, name=name or code)
                db.add(fund)
            latest = external[0]
            try:
                fund.latest_nav = latest["nav"]
                fund.latest_nav_date = date.fromisoformat(latest["date"])
            except Exception:
                pass
            db.commit()

        # 重新查询
        navs = db.query(models.DailyNetValue).filter(
            models.DailyNetValue.fund_code == code,
            models.DailyNetValue.date >= start,
            models.DailyNetValue.date <= end
        ).order_by(models.DailyNetValue.date).all()

    # 组装返回
    fund = db.query(models.Fund).filter(models.Fund.code == code).first()
    latest = None
    if fund and fund.latest_nav:
        latest = {"date": fund.latest_nav_date.isoformat() if fund.latest_nav_date else end.isoformat(), "nav": fund.latest_nav}

    # 计算当日涨幅（相对前一个交易日）
    daily_change = None
    if len(navs) >= 2:
        daily_change = (navs[-1].nav - navs[-2].nav) / navs[-2].nav
    elif len(navs) == 1:
        prev = db.query(models.DailyNetValue).filter(
            models.DailyNetValue.fund_code == code,
            models.DailyNetValue.date < navs[0].date
        ).order_by(models.DailyNetValue.date.desc()).first()
        if prev and prev.nav:
            daily_change = (navs[0].nav - prev.nav) / prev.nav

    return {
        "code": code,
        "name": fund.name if fund else code,
        "history": [{"date": n.date.isoformat(), "nav": n.nav} for n in navs],
        "latest": latest,
        "daily_change": daily_change
    }

@router.get("/{code}/intraday")
async def fund_intraday(code: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    """获取基金最近交易日的盘中估算净值快照（分时走势）"""
    target_date = date.today()
    if not is_trading_day(target_date):
        target_date = last_trading_day(target_date)

    start = datetime.combine(target_date, time.min)
    end = datetime.combine(target_date, time(23, 59, 59))
    snapshots = db.query(models.FundEstimateSnapshot).filter(
        models.FundEstimateSnapshot.fund_code == code,
        models.FundEstimateSnapshot.snapshot_time >= start,
        models.FundEstimateSnapshot.snapshot_time <= end
    ).order_by(models.FundEstimateSnapshot.snapshot_time).all()

    result = []
    for s in snapshots:
        result.append({"time": s.snapshot_time.strftime("%H:%M"), "nav": s.estimate_nav})

    # 如果没有快照，尝试实时抓取一个点（优先估算净值，否则回退到确认净值）
    if not result:
        data = await fetch_fund_data(code)
        if data:
            nav_value = data.get("estimate_nav")
            if nav_value is None:
                nav_value = data.get("nav")
            if nav_value is not None:
                est_time = data.get("estimate_time")
                if est_time:
                    try:
                        t = datetime.strptime(est_time, "%Y-%m-%d %H:%M")
                        time_str = t.strftime("%H:%M")
                    except ValueError:
                        time_str = datetime.now().strftime("%H:%M")
                else:
                    time_str = datetime.now().strftime("%H:%M")
                result.append({"time": time_str, "nav": nav_value})

    # 获取前一天确认净值作为基准线
    prev_date = last_trading_day(target_date)
    baseline_nav = None
    prev = db.query(models.DailyNetValue).filter(
        models.DailyNetValue.fund_code == code,
        models.DailyNetValue.date == prev_date
    ).first()
    if prev:
        baseline_nav = prev.nav
    else:
        fund = db.query(models.Fund).filter(models.Fund.code == code).first()
        if fund and fund.latest_nav_date and fund.latest_nav_date == prev_date:
            baseline_nav = fund.latest_nav

    fund = db.query(models.Fund).filter(models.Fund.code == code).first()
    return {
        "code": code,
        "name": fund.name if fund else code,
        "date": target_date.isoformat(),
        "data": result,
        "baseline_nav": baseline_nav
    }
