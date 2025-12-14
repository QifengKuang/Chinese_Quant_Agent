"""
数据库模型和初始化
"""

from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text, Enum as SQLEnum
from sqlalchemy.orm import sessionmaker, declarative_base
from datetime import datetime
from enum import Enum
import os
from config import config

Base = declarative_base()


class StrategyStatus(Enum):
    """策略状态"""
    INCUBATOR = "孵化中"  # 刚生成，等待回测
    ACTIVE = "活跃"  # 回测通过，可以交易
    SHADOW = "影子交易"  # 影子交易中
    APM_SIM = "APM模拟盘"  # APM模拟盘交易中
    RETIRED = "已淘汰"  # 表现不佳，已淘汰


class Strategy(Base):
    """策略表"""
    __tablename__ = 'strategies'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    code_content = Column(Text, nullable=False)
    strategy_type = Column(String(50))
    model_version = Column(String(20), default="2.1-astock")
    
    status = Column(SQLEnum(StrategyStatus), default=StrategyStatus.INCUBATOR)
    score = Column(Float, default=0.0)
    
    # 性能指标
    total_trades = Column(Integer, default=0)
    winning_trades = Column(Integer, default=0)
    total_return = Column(Float, default=0.0)
    sharpe_ratio = Column(Float, default=0.0)
    max_drawdown = Column(Float, default=0.0)
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    retired_at = Column(DateTime, nullable=True)
    retired_reason = Column(String(200), nullable=True)


class BacktestResult(Base):
    """回测结果表"""
    __tablename__ = 'backtest_results'
    
    id = Column(Integer, primary_key=True)
    strategy_id = Column(Integer, nullable=False)
    symbol = Column(String(20), nullable=False)
    
    # 回测参数
    start_date = Column(DateTime)
    end_date = Column(DateTime)
    initial_cash = Column(Float)
    
    # 回测结果
    final_value = Column(Float)
    total_return = Column(Float)
    sharpe_ratio = Column(Float)
    max_drawdown = Column(Float)
    
    # 交易统计
    total_trades = Column(Integer)
    winning_trades = Column(Integer)
    losing_trades = Column(Integer)
    win_rate = Column(Float)
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.now)


class Trade(Base):
    """交易记录表"""
    __tablename__ = 'trades'
    
    id = Column(Integer, primary_key=True)
    strategy_id = Column(Integer, nullable=False)
    symbol = Column(String(20), nullable=False)
    
    # 交易信息
    side = Column(String(10))  # BUY, SELL
    quantity = Column(Integer)
    price = Column(Float)
    commission = Column(Float, default=0.0)
    
    # 交易类型
    trade_type = Column(String(20), default="SHADOW")  # SHADOW, APM_SIM, REAL
    
    # 时间戳
    trade_time = Column(DateTime, default=datetime.now)
    
    # 备注
    note = Column(String(200), nullable=True)


class Position(Base):
    """持仓表"""
    __tablename__ = 'positions'
    
    id = Column(Integer, primary_key=True)
    strategy_id = Column(Integer, nullable=False)
    symbol = Column(String(20), nullable=False)
    
    # 持仓信息
    quantity = Column(Integer)
    avg_price = Column(Float)
    current_price = Column(Float)
    
    # 盈亏
    unrealized_pnl = Column(Float, default=0.0)
    realized_pnl = Column(Float, default=0.0)
    
    # 交易类型
    trade_type = Column(String(20), default="SHADOW")  # SHADOW, APM_SIM, REAL
    
    # 买入日期（用于T+1检查）
    buy_date = Column(DateTime)
    
    # 时间戳
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class Account(Base):
    """账户表"""
    __tablename__ = 'accounts'
    
    id = Column(Integer, primary_key=True)
    account_type = Column(String(20))  # SHADOW, APM_SIM, REAL
    
    # 资金信息
    cash = Column(Float)
    market_value = Column(Float, default=0.0)
    total_value = Column(Float)
    
    # 盈亏
    total_pnl = Column(Float, default=0.0)
    daily_pnl = Column(Float, default=0.0)
    
    # 时间戳
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)


# 数据库初始化
def init_db():
    """初始化数据库"""
    if not config:
        print("⚠️ 配置未初始化，跳过数据库初始化")
        return None
    
    db_uri = os.getenv('DB_URI', 'sqlite:///astock_quant.db')
    engine = create_engine(db_uri, echo=False)
    
    # 创建所有表
    Base.metadata.create_all(engine)
    
    print(f"✅ 数据库初始化完成: {db_uri}")
    return engine


def get_session():
    """获取数据库会话"""
    db_uri = os.getenv('DB_URI', 'sqlite:///astock_quant.db')
    engine = create_engine(db_uri, echo=False)
    Session = sessionmaker(bind=engine)
    return Session()


def init_shadow_account(initial_cash: float = 100000.0):
    """初始化影子账户"""
    session = get_session()
    
    # 检查是否已存在
    account = session.query(Account).filter_by(account_type='SHADOW').first()
    
    if not account:
        account = Account(
            account_type='SHADOW',
            cash=initial_cash,
            total_value=initial_cash
        )
        session.add(account)
        session.commit()
        print(f"✅ 创建影子账户，初始资金: ¥{initial_cash:,.2f}")
    else:
        print(f"✅ 影子账户已存在，当前资金: ¥{account.cash:,.2f}")
    
    session.close()
    return account


def init_apm_account(initial_cash: float = 100000.0):
    """初始化APM模拟盘账户"""
    session = get_session()
    
    account = session.query(Account).filter_by(account_type='APM_SIM').first()
    
    if not account:
        account = Account(
            account_type='APM_SIM',
            cash=initial_cash,
            total_value=initial_cash
        )
        session.add(account)
        session.commit()
        print(f"✅ 创建APM模拟盘账户，初始资金: ¥{initial_cash:,.2f}")
    else:
        print(f"✅ APM模拟盘账户已存在，当前资金: ¥{account.cash:,.2f}")
    
    session.close()
    return account


if __name__ == "__main__":
    print("🚀 初始化A股量化智能体数据库...")
    
    # 初始化数据库
    init_db()
    
    # 初始化账户
    init_shadow_account()
    init_apm_account()
    
    print("\n✅ 数据库初始化完成！")
