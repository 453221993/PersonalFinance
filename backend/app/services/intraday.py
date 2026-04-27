from datetime import date, datetime, time
from zoneinfo import ZoneInfo
from sqlalchemy.orm import Session
from app import models
from app.services.fund_data import fetch_fund_data
from app.services.trade_calendar import is_trading_day

TZ_SH = ZoneInfo("Asia/Shanghai")

async def capture_estimate_snapshots(db: Session):
    """抓取所有基金的盘中估算净值并保存快照，只保留最近一个交易日的数据"""
    now = datetime.now(TZ_SH)
    today = now.date()
    if not is_trading_day(today):
        return

    t = now.time()
    in_morning = time(9, 25) <= t <= time(11, 35)
    in_afternoon = time(12, 55) <= t <= time(16, 30)
    if not (in_morning or in_afternoon):
        return

    # 清理非当天的旧快照
    db.query(models.FundEstimateSnapshot).filter(
        models.FundEstimateSnapshot.snapshot_time < datetime.combine(today, time.min)
    ).delete(synchronize_session=False)

    snapshot_time = now.replace(second=0, microsecond=0)
    funds = db.query(models.Fund).all()
    for fund in funds:
        data = await fetch_fund_data(fund.code)
        if not data or data.get("estimate_nav") is None:
            continue
        estimate_nav = data["estimate_nav"]
        # 同步更新 Fund.estimate_nav，让持仓列表能反映盘中实时估算
        fund.estimate_nav = estimate_nav
        # 使用数据源自带的 estimate_time（天天基金的 gztime），不要用服务器 now，
        # 否则 QDII 的陈旧数据会被误判为当天
        estimate_time_str = data.get("estimate_time")
        if estimate_time_str:
            fund.estimate_time = datetime.strptime(estimate_time_str, "%Y-%m-%d %H:%M")
        else:
            fund.estimate_time = now
        existing = db.query(models.FundEstimateSnapshot).filter(
            models.FundEstimateSnapshot.fund_code == fund.code,
            models.FundEstimateSnapshot.snapshot_time == snapshot_time
        ).first()
        if existing:
            existing.estimate_nav = estimate_nav
        else:
            db.add(models.FundEstimateSnapshot(
                fund_code=fund.code,
                snapshot_time=snapshot_time,
                estimate_nav=estimate_nav
            ))
    db.commit()
