from datetime import datetime, date
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Date, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    phone = Column(String, nullable=True)
    password_hash = Column(String, nullable=False)
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.now)

    holdings = relationship("Holding", back_populates="user", cascade="all, delete-orphan")
    daily_profits = relationship("DailyProfit", back_populates="user", cascade="all, delete-orphan")

class Fund(Base):
    __tablename__ = "funds"

    code = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    category = Column(String, nullable=True)
    latest_nav = Column(Float, nullable=True)
    latest_nav_date = Column(Date, nullable=True)
    estimate_nav = Column(Float, nullable=True)
    estimate_time = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    holdings = relationship("Holding", back_populates="fund")
    daily_navs = relationship("DailyNetValue", back_populates="fund", cascade="all, delete-orphan")

class Holding(Base):
    __tablename__ = "holdings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    fund_code = Column(String, ForeignKey("funds.code"), nullable=False)
    shares = Column(Float, nullable=False, default=0)
    cost_nav = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    user = relationship("User", back_populates="holdings")
    fund = relationship("Fund", back_populates="holdings")

class DailyNetValue(Base):
    __tablename__ = "daily_net_values"

    id = Column(Integer, primary_key=True, index=True)
    fund_code = Column(String, ForeignKey("funds.code"), nullable=False)
    date = Column(Date, nullable=False)
    nav = Column(Float, nullable=False)

    fund = relationship("Fund", back_populates="daily_navs")

    __table_args__ = (UniqueConstraint("fund_code", "date", name="uq_fund_date"),)

class FundEstimateSnapshot(Base):
    __tablename__ = "fund_estimate_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    fund_code = Column(String, nullable=False, index=True)
    snapshot_time = Column(DateTime, nullable=False)
    estimate_nav = Column(Float, nullable=False)

    __table_args__ = (UniqueConstraint("fund_code", "snapshot_time", name="uq_fund_snapshot_time"),)

class DailyProfit(Base):
    __tablename__ = "daily_profits"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    date = Column(Date, nullable=False)
    total_profit = Column(Float, nullable=False, default=0)
    total_asset = Column(Float, nullable=False, default=0)

    user = relationship("User", back_populates="daily_profits")

    __table_args__ = (UniqueConstraint("user_id", "date", name="uq_user_date"),)
