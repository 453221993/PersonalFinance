from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel, ConfigDict

# ========== User Schemas ==========

class UserBase(BaseModel):
    username: str
    phone: Optional[str] = None

class UserCreate(UserBase):
    password: str

class UserOut(UserBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    is_admin: bool
    created_at: datetime

class UserLogin(BaseModel):
    username: str
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"

# ========== Fund Schemas ==========

class FundBase(BaseModel):
    code: str
    name: str
    category: Optional[str] = None

class FundOut(FundBase):
    model_config = ConfigDict(from_attributes=True)
    latest_nav: Optional[float] = None
    latest_nav_date: Optional[date] = None
    estimate_nav: Optional[float] = None
    estimate_time: Optional[datetime] = None

class FundSearchItem(BaseModel):
    code: str
    name: str

# ========== Holding Schemas ==========

class HoldingCreate(BaseModel):
    fund_code: str
    amount: float
    total_profit: float

class HoldingUpdate(BaseModel):
    amount: float
    total_profit: float

class HoldingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    fund_code: str
    fund_name: str
    shares: float
    cost_nav: Optional[float] = None
    latest_nav: Optional[float] = None
    estimate_nav: Optional[float] = None
    amount: float
    daily_profit: float
    total_profit: float
    created_at: datetime

# ========== Profit Schemas ==========

class DailyProfitOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    date: date
    total_profit: float
    total_asset: float

class CalendarDay(BaseModel):
    date: date
    profit: Optional[float] = None
    is_trading_day: bool = True

class ProfitSummary(BaseModel):
    period: str
    total_profit: float
    total_asset: float

class DashboardStats(BaseModel):
    total_profit_today: float
    total_asset: float
    holding_count: int
