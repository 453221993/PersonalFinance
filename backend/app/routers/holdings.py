from datetime import date, datetime
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app import models, schemas
from app.database import get_db
from app.dependencies import get_current_user
from app.services.fund_data import fetch_fund_data, fetch_fund_history, search_funds
from app.services.trade_calendar import last_trading_day

TZ_SH = ZoneInfo("Asia/Shanghai")

router = APIRouter(prefix="/holdings", tags=["holdings"])

def calc_holding_values(amount: float, total_profit: float, nav: float):
    """根据持仓金额、持有收益和当前净值计算份额和成本净值"""
    shares = amount / nav
    cost = amount - total_profit
    cost_nav = cost / shares if shares else None
    return shares, cost_nav

async def backfill_fund_name(fund: models.Fund) -> bool:
    """实时源拿不到 name 时，通过搜索接口补上。返回是否更新"""
    if fund.name and fund.name != fund.code:
        return False
    results = await search_funds(fund.code)
    for item in results:
        if item.get("code") == fund.code and item.get("name"):
            fund.name = item["name"]
            return True
    return False

@router.get("", response_model=list[schemas.HoldingOut])
async def get_holdings(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    holdings = db.query(models.Holding).filter(models.Holding.user_id == current_user.id).all()
    result = []
    today = datetime.now(TZ_SH).date()
    for h in holdings:
        fund = h.fund
        latest_nav = fund.latest_nav if fund else None

        # 只使用当天的 estimate_nav，防止 QDII 等陈旧数据干扰
        use_estimate = (
            fund.estimate_nav is not None
            and fund.estimate_time is not None
            and fund.estimate_time.date() == today
        )
        current_nav = fund.estimate_nav if use_estimate else latest_nav

        prev_date = last_trading_day()
        prev_nav = None
        if fund:
            prev = db.query(models.DailyNetValue).filter(
                models.DailyNetValue.fund_code == fund.code,
                models.DailyNetValue.date == prev_date
            ).first()
            prev_nav = prev.nav if prev else latest_nav

            # 如果 current_nav 和 prev_nav 相同（都是 latest_nav），找更早的 DNV
            if current_nav == prev_nav and fund.latest_nav_date:
                # 但今天已有 DNV 且值相同时，说明今日相对 prev_date 确实无涨跌，不回退
                today_dnv = db.query(models.DailyNetValue).filter(
                    models.DailyNetValue.fund_code == fund.code,
                    models.DailyNetValue.date == today
                ).first()
                if not (today_dnv and today_dnv.nav == current_nav):
                    earlier = db.query(models.DailyNetValue).filter(
                        models.DailyNetValue.fund_code == fund.code,
                        models.DailyNetValue.date < fund.latest_nav_date
                    ).order_by(models.DailyNetValue.date.desc()).first()
                    if earlier:
                        prev_nav = earlier.nav

        amount = h.shares * (current_nav or 0)
        daily_profit = h.shares * (current_nav - prev_nav) if current_nav and prev_nav else 0
        total_profit = h.shares * ((current_nav or 0) - (h.cost_nav or 0)) if h.cost_nav else 0

        result.append(schemas.HoldingOut(
            id=h.id,
            fund_code=h.fund_code,
            fund_name=fund.name if fund else h.fund_code,
            shares=h.shares,
            cost_nav=h.cost_nav,
            latest_nav=latest_nav,
            estimate_nav=fund.estimate_nav if fund else None,
            amount=amount,
            daily_profit=daily_profit,
            total_profit=total_profit,
            created_at=h.created_at
        ))
    return result

@router.post("", response_model=schemas.HoldingOut)
async def create_holding(h_in: schemas.HoldingCreate, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    fund = db.query(models.Fund).filter(models.Fund.code == h_in.fund_code).first()
    fetched = None
    if not fund:
        fetched = await fetch_fund_data(h_in.fund_code)
        name = fetched.get("name") if fetched else h_in.fund_code
        nav_date_str = fetched.get("nav_date") if fetched else None
        nav_date = date.fromisoformat(nav_date_str) if nav_date_str else None
        estimate_time = None
        if fetched and fetched.get("estimate_time"):
            estimate_time = datetime.strptime(fetched["estimate_time"], "%Y-%m-%d %H:%M")
        fund = models.Fund(
            code=h_in.fund_code,
            name=name or h_in.fund_code,
            latest_nav=(fetched.get("nav") if fetched else None),
            latest_nav_date=nav_date,
            estimate_nav=(fetched.get("estimate_nav") if fetched else None),
            estimate_time=estimate_time,
        )
        db.add(fund)
        db.commit()

    today = datetime.now(TZ_SH).date()
    use_estimate = (
        fund.estimate_nav is not None
        and fund.estimate_time is not None
        and fund.estimate_time.date() == today
    )
    current_nav = fund.estimate_nav if use_estimate else fund.latest_nav
    if not current_nav:
        # 尝试实时抓取（QDII 等场景下 nav 可能为空，则退回 estimate_nav）
        if fetched is None:
            fetched = await fetch_fund_data(h_in.fund_code)
        nav_value = fetched.get("nav") if fetched else None
        est_value = fetched.get("estimate_nav") if fetched else None
        if nav_value:
            nav_date_str = fetched.get("nav_date") if fetched else None
            fund.latest_nav = nav_value
            fund.latest_nav_date = date.fromisoformat(nav_date_str) if nav_date_str else None
            current_nav = nav_value
        elif est_value:
            fund.estimate_nav = est_value
            est_time_str = fetched.get("estimate_time") if fetched else None
            if est_time_str:
                fund.estimate_time = datetime.strptime(est_time_str, "%Y-%m-%d %H:%M")
            else:
                fund.estimate_time = datetime.now(TZ_SH)
            current_nav = est_value
        if current_nav:
            db.commit()

    if not current_nav:
        # 实时源全失败（如 QDII 暂停估值 / 第三方接口限流），回退到历史净值最近一个交易日
        history = await fetch_fund_history(h_in.fund_code, days=5)
        if history and history[0].get("nav"):
            current_nav = history[0]["nav"]
            fund.latest_nav = current_nav
            await backfill_fund_name(fund)
            db.commit()

    if not current_nav:
        raise HTTPException(status_code=400, detail="无法获取该基金当前净值，请稍后重试")

    shares, cost_nav = calc_holding_values(h_in.amount, h_in.total_profit, current_nav)

    holding = models.Holding(
        user_id=current_user.id,
        fund_code=h_in.fund_code,
        shares=shares,
        cost_nav=cost_nav
    )
    db.add(holding)
    db.commit()
    db.refresh(holding)

    prev_date = last_trading_day()
    prev = db.query(models.DailyNetValue).filter(
        models.DailyNetValue.fund_code == fund.code,
        models.DailyNetValue.date == prev_date
    ).first()
    prev_nav = prev.nav if prev else fund.latest_nav

    return schemas.HoldingOut(
        id=holding.id,
        fund_code=holding.fund_code,
        fund_name=fund.name,
        shares=holding.shares,
        cost_nav=holding.cost_nav,
        latest_nav=fund.latest_nav,
        estimate_nav=fund.estimate_nav,
        amount=h_in.amount,
        daily_profit=holding.shares * ((current_nav or 0) - (prev_nav or 0)),
        total_profit=h_in.total_profit,
        created_at=holding.created_at
    )

@router.put("/{holding_id}", response_model=schemas.HoldingOut)
async def update_holding(holding_id: int, h_in: schemas.HoldingUpdate, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    h = db.query(models.Holding).filter(models.Holding.id == holding_id, models.Holding.user_id == current_user.id).first()
    if not h:
        raise HTTPException(status_code=404, detail="Holding not found")

    fund = h.fund
    today = datetime.now(TZ_SH).date()
    use_estimate = (
        fund.estimate_nav is not None
        and fund.estimate_time is not None
        and fund.estimate_time.date() == today
    ) if fund else False
    current_nav = (fund.estimate_nav if use_estimate else fund.latest_nav) if fund else None
    if not current_nav and fund:
        data = await fetch_fund_data(fund.code)
        nav_value = data.get("nav") if data else None
        est_value = data.get("estimate_nav") if data else None
        if nav_value:
            nav_date_str = data.get("nav_date") if data else None
            fund.latest_nav = nav_value
            fund.latest_nav_date = date.fromisoformat(nav_date_str) if nav_date_str else None
            current_nav = nav_value
        elif est_value:
            fund.estimate_nav = est_value
            est_time_str = data.get("estimate_time") if data else None
            if est_time_str:
                fund.estimate_time = datetime.strptime(est_time_str, "%Y-%m-%d %H:%M")
            else:
                fund.estimate_time = datetime.now(TZ_SH)
            current_nav = est_value
        if current_nav:
            db.commit()

    if not current_nav and fund:
        # 实时源全失败，回退到历史净值最近一个交易日
        history = await fetch_fund_history(fund.code, days=5)
        if history and history[0].get("nav"):
            current_nav = history[0]["nav"]
            fund.latest_nav = current_nav
            db.commit()

    if not current_nav:
        raise HTTPException(status_code=400, detail="无法获取该基金当前净值，请稍后重试")

    shares, cost_nav = calc_holding_values(h_in.amount, h_in.total_profit, current_nav)
    h.shares = shares
    h.cost_nav = cost_nav
    db.commit()
    db.refresh(h)

    return schemas.HoldingOut(
        id=h.id,
        fund_code=h.fund_code,
        fund_name=fund.name if fund else h.fund_code,
        shares=h.shares,
        cost_nav=h.cost_nav,
        latest_nav=fund.latest_nav if fund else None,
        estimate_nav=fund.estimate_nav if fund else None,
        amount=h_in.amount,
        daily_profit=0,
        total_profit=h_in.total_profit,
        created_at=h.created_at
    )

@router.delete("/{holding_id}")
def delete_holding(holding_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    h = db.query(models.Holding).filter(models.Holding.id == holding_id, models.Holding.user_id == current_user.id).first()
    if not h:
        raise HTTPException(status_code=404, detail="Holding not found")
    db.delete(h)
    db.commit()
    return {"ok": True}
