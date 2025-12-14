"""
A股量化智能体 v2.1 - 全局配置
基于Backtrader框架 + APM数据 + 国金证券
"""

import os
from dataclasses import dataclass, field
from typing import List
from dotenv import load_dotenv

load_dotenv()


@dataclass
class LLMConfig:
    """LLM配置 - OpenRouter + Claude Sonnet 4.5"""
    api_key: str = field(default_factory=lambda: os.getenv('OPENROUTER_API_KEY', ''))
    base_url: str = "https://openrouter.ai/api/v1"
    model: str = field(default_factory=lambda: os.getenv('LLM_MODEL', 'anthropic/claude-sonnet-4-20250514'))
    temperature: float = field(default_factory=lambda: float(os.getenv('LLM_TEMPERATURE', '0.7')))
    max_tokens: int = field(default_factory=lambda: int(os.getenv('LLM_MAX_TOKENS', '4000')))
    
    def __post_init__(self):
        if not self.api_key:
            raise ValueError(
                "未设置OpenRouter API密钥！\n"
                "请在项目根目录创建.env文件，添加：\n"
                "OPENROUTER_API_KEY=your_key_here"
            )


@dataclass
class QMTConfig:
    """QMT国金证券配置"""
    qmt_path: str = field(default_factory=lambda: os.getenv(
        'QMT_PATH', 
        r'D:\国金证券QMT交易端\bin.x64\Lib\site-packages'
    ))
    account_id: str = field(default_factory=lambda: os.getenv('QMT_ACCOUNT_ID', ''))
    enable_apm_simulation: bool = field(default_factory=lambda: os.getenv('ENABLE_APM_SIMULATION', 'false').lower() == 'true')


@dataclass
class TradingConfig:
    """A股交易配置"""
    # A股股票池（沪深300成分股代表 + 创业板龙头）
    symbols: List[str] = field(default_factory=lambda: [
        # 银行
        "600036.SH", "601398.SH", "601939.SH", "601288.SH", "600000.SH",
        # 保险
        "601318.SH", "601601.SH", "601336.SH",
        # 证券
        "600030.SH", "601688.SH", "600999.SH",
        # 白酒
        "600519.SH", "000858.SZ", "000568.SZ", "603369.SH",
        # 医药
        "600276.SH", "000661.SZ", "300015.SZ", "002252.SZ",
        # 食品饮料
        "600887.SH", "000895.SZ", "603288.SH",
        # 家电
        "000333.SZ", "600690.SH", "000651.SZ",
        # 新能源
        "300750.SZ", "002594.SZ", "300124.SZ", "002460.SZ",
        # 汽车
        "600104.SH", "002594.SZ", "601633.SH",
        # 科技
        "000063.SZ", "002415.SZ", "300059.SZ", "002475.SZ",
        # 地产
        "000002.SZ", "600048.SH", "001979.SZ",
        # 化工
        "600309.SH", "600426.SH", "002648.SZ",
        # 建筑
        "601668.SH", "601186.SH", "600585.SH",
        # 钢铁
        "600019.SH", "000709.SZ",
        # 煤炭
        "601088.SH", "601225.SH",
        # 电力
        "600900.SH", "600011.SH",
        # 通信
        "600050.SH", "000063.SZ",
        # 军工
        "600893.SH", "002013.SZ",
        # ETF
        "510300.SH", "510500.SH", "159915.SZ", "512100.SH"
    ])
    
    # 初始资金
    initial_cash: float = field(default_factory=lambda: float(os.getenv('INITIAL_CASH', '100000.0')))
    
    # A股手续费（更贴近实际）
    commission_rate: float = 0.0003  # 万三佣金
    stamp_tax: float = 0.001  # 卖出时千分之一印花税
    min_commission: float = 5.0  # 最低5元佣金
    
    # A股交易规则
    min_lot_size: int = 100  # 最小100股（1手）
    price_tick: float = 0.01  # 最小价格变动0.01元
    
    # 涨跌停限制
    limit_up_pct: float = 0.10  # 普通股票涨停10%
    limit_down_pct: float = -0.10  # 普通股票跌停10%
    st_limit_pct: float = 0.05  # ST股票涨跌停5%
    cyb_limit_pct: float = 0.20  # 创业板/科创板涨跌停20%


@dataclass
class BacktestConfig:
    """回测配置"""
    start_date: str = "2023-01-01"
    end_date: str = "2024-12-31"
    
    # 回测股票数（从symbols中随机抽取）
    test_symbols_count: int = 5


@dataclass
class DarwinConfig:
    """达尔文选择配置"""
    # 淘汰阈值
    min_trades: int = 10
    min_avg_return: float = 0.05      # 5%
    max_drawdown_limit: float = -0.15  # -15%
    min_sharpe: float = 0.3
    
    # 晋升阈值
    active_min_sharpe: float = 1.0
    active_min_return: float = 0.15    # 15%
    active_max_drawdown: float = -0.10  # -10%
    active_min_trades: int = 20


@dataclass
class FactoryConfig:
    """策略工厂配置 - A股特色策略"""
    strategy_ideas: List[dict] = field(default_factory=lambda: [
        # 动量策略
        {"topic": "A股双均线交叉突破", "type": "momentum"},
        {"topic": "MACD动量配合成交量放大", "type": "momentum"},
        {"topic": "ADX趋势跟踪策略", "type": "momentum"},
        {"topic": "抛物线SAR趋势骑乘", "type": "momentum"},
        {"topic": "均线多头排列突破", "type": "momentum"},
        
        # 均值回归
        {"topic": "RSI超卖反弹策略", "type": "mean_reversion"},
        {"topic": "布林带挤压突破", "type": "mean_reversion"},
        {"topic": "KDJ金叉抄底", "type": "mean_reversion"},
        {"topic": "威廉指标超卖反弹", "type": "mean_reversion"},
        {"topic": "Z-Score均值回归", "type": "mean_reversion"},
        
        # 突破策略
        {"topic": "唐奇安通道突破", "type": "breakout"},
        {"topic": "ATR波动率突破", "type": "breakout"},
        {"topic": "成交量异动突破", "type": "breakout"},
        {"topic": "关键支撑位突破", "type": "breakout"},
        {"topic": "盘整突破策略", "type": "breakout"},
        
        # A股特色策略
        {"topic": "北向资金流入跟随", "type": "a_share_special"},
        {"topic": "涨停板次日跟进", "type": "a_share_special"},
        {"topic": "ST摘帽反转", "type": "a_share_special"},
        {"topic": "题材板块轮动", "type": "a_share_special"},
        {"topic": "龙头战法", "type": "a_share_special"},
    ])


@dataclass
class MarketHours:
    """A股交易时间"""
    morning_start: str = "09:30"
    morning_end: str = "11:30"
    afternoon_start: str = "13:00"
    afternoon_end: str = "15:00"
    
    # 集合竞价
    call_auction_start: str = "09:15"
    call_auction_end: str = "09:25"


@dataclass
class Config:
    """全局配置容器"""
    llm: LLMConfig = field(default_factory=LLMConfig)
    qmt: QMTConfig = field(default_factory=QMTConfig)
    trading: TradingConfig = field(default_factory=TradingConfig)
    backtest: BacktestConfig = field(default_factory=BacktestConfig)
    darwin: DarwinConfig = field(default_factory=DarwinConfig)
    factory: FactoryConfig = field(default_factory=FactoryConfig)
    market_hours: MarketHours = field(default_factory=MarketHours)
    
    def validate(self):
        """验证配置"""
        if not self.llm.api_key:
            raise ValueError("请配置OpenRouter API密钥")
        
        if self.qmt.enable_apm_simulation and not self.qmt.account_id:
            raise ValueError("启用APM模拟盘需要配置账户ID")
        
        print("✅ 配置验证通过")


# 全局配置实例
try:
    config = Config()
except ValueError as e:
    print(f"⚠️ 配置错误: {e}")
    print(f"请检查.env文件或环境变量")
    config = None
