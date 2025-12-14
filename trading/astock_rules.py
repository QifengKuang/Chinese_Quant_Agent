"""
A股交易规则适配层
处理T+1、涨跌停、交易时间等A股特有规则
"""

from datetime import datetime, time
from typing import Optional, Tuple
from enum import Enum
from config import config


class StockType(Enum):
    """股票类型"""
    NORMAL = "normal"  # 普通股票
    ST = "st"  # ST股票
    CYB = "cyb"  # 创业板/科创板


class AStockRules:
    """
    A股交易规则管理器
    """
    
    def __init__(self):
        self.market_hours = config.market_hours if config else None
    
    def get_stock_type(self, symbol: str) -> StockType:
        """
        判断股票类型
        
        Args:
            symbol: 股票代码，如 "600519.SH"
        
        Returns:
            StockType: 股票类型
        """
        # ST股票
        if 'ST' in symbol.upper():
            return StockType.ST
        
        # 创业板（300/301开头）和科创板（688开头）
        code = symbol.split('.')[0]
        if code.startswith(('300', '301', '688')):
            return StockType.CYB
        
        return StockType.NORMAL
    
    def get_limit_pct(self, symbol: str) -> Tuple[float, float]:
        """
        获取涨跌停限制
        
        Args:
            symbol: 股票代码
        
        Returns:
            Tuple[float, float]: (涨停百分比, 跌停百分比)
        """
        stock_type = self.get_stock_type(symbol)
        
        if stock_type == StockType.ST:
            return (config.trading.st_limit_pct, -config.trading.st_limit_pct)
        elif stock_type == StockType.CYB:
            return (config.trading.cyb_limit_pct, -config.trading.cyb_limit_pct)
        else:
            return (config.trading.limit_up_pct, config.trading.limit_down_pct)
    
    def calculate_limit_price(
        self, 
        symbol: str, 
        prev_close: float
    ) -> Tuple[float, float]:
        """
        计算涨跌停价格
        
        Args:
            symbol: 股票代码
            prev_close: 昨收价
        
        Returns:
            Tuple[float, float]: (涨停价, 跌停价)
        """
        limit_up_pct, limit_down_pct = self.get_limit_pct(symbol)
        
        limit_up = prev_close * (1 + limit_up_pct)
        limit_down = prev_close * (1 + limit_down_pct)
        
        # 四舍五入到分
        limit_up = round(limit_up, 2)
        limit_down = round(limit_down, 2)
        
        return (limit_up, limit_down)
    
    def is_price_limit(
        self, 
        symbol: str, 
        current_price: float, 
        prev_close: float
    ) -> Tuple[bool, bool]:
        """
        判断是否涨跌停
        
        Args:
            symbol: 股票代码
            current_price: 当前价格
            prev_close: 昨收价
        
        Returns:
            Tuple[bool, bool]: (是否涨停, 是否跌停)
        """
        limit_up, limit_down = self.calculate_limit_price(symbol, prev_close)
        
        is_limit_up = abs(current_price - limit_up) < 0.01
        is_limit_down = abs(current_price - limit_down) < 0.01
        
        return (is_limit_up, is_limit_down)
    
    def adjust_price_to_tick(self, price: float) -> float:
        """
        调整价格到最小变动单位
        
        Args:
            price: 原始价格
        
        Returns:
            float: 调整后的价格
        """
        tick = config.trading.price_tick
        return round(price / tick) * tick
    
    def adjust_quantity_to_lot(self, quantity: int) -> int:
        """
        调整数量到整手
        
        Args:
            quantity: 原始数量
        
        Returns:
            int: 调整后的数量（100的整数倍）
        """
        lot_size = config.trading.min_lot_size
        return (quantity // lot_size) * lot_size
    
    def is_trading_time(self, dt: datetime = None) -> bool:
        """
        判断是否在交易时间内
        
        Args:
            dt: 日期时间，None表示当前时间
        
        Returns:
            bool: 是否在交易时间
        """
        if dt is None:
            dt = datetime.now()
        
        current_time = dt.time()
        
        # 上午交易时间
        morning_start = time.fromisoformat(self.market_hours.morning_start)
        morning_end = time.fromisoformat(self.market_hours.morning_end)
        
        # 下午交易时间
        afternoon_start = time.fromisoformat(self.market_hours.afternoon_start)
        afternoon_end = time.fromisoformat(self.market_hours.afternoon_end)
        
        in_morning = morning_start <= current_time <= morning_end
        in_afternoon = afternoon_start <= current_time <= afternoon_end
        
        return in_morning or in_afternoon
    
    def is_call_auction_time(self, dt: datetime = None) -> bool:
        """
        判断是否在集合竞价时间
        
        Args:
            dt: 日期时间
        
        Returns:
            bool: 是否在集合竞价时间
        """
        if dt is None:
            dt = datetime.now()
        
        current_time = dt.time()
        
        auction_start = time.fromisoformat(self.market_hours.call_auction_start)
        auction_end = time.fromisoformat(self.market_hours.call_auction_end)
        
        return auction_start <= current_time <= auction_end
    
    def can_buy(self, symbol: str, price: float, prev_close: float) -> Tuple[bool, str]:
        """
        检查是否可以买入
        
        Args:
            symbol: 股票代码
            price: 买入价格
            prev_close: 昨收价
        
        Returns:
            Tuple[bool, str]: (是否可以买入, 原因)
        """
        # 检查是否涨停
        is_limit_up, _ = self.is_price_limit(symbol, price, prev_close)
        if is_limit_up:
            return (False, "涨停无法买入")
        
        # 检查价格是否合理
        limit_up, limit_down = self.calculate_limit_price(symbol, prev_close)
        if price > limit_up:
            return (False, f"价格超过涨停价 {limit_up:.2f}")
        if price < limit_down:
            return (False, f"价格低于跌停价 {limit_down:.2f}")
        
        return (True, "")
    
    def can_sell(
        self, 
        symbol: str, 
        price: float, 
        prev_close: float,
        buy_date: datetime,
        current_date: datetime
    ) -> Tuple[bool, str]:
        """
        检查是否可以卖出（考虑T+1）
        
        Args:
            symbol: 股票代码
            price: 卖出价格
            prev_close: 昨收价
            buy_date: 买入日期
            current_date: 当前日期
        
        Returns:
            Tuple[bool, str]: (是否可以卖出, 原因)
        """
        # T+1规则检查
        if buy_date.date() >= current_date.date():
            return (False, "T+1限制：今日买入无法卖出")
        
        # 检查是否跌停
        _, is_limit_down = self.is_price_limit(symbol, price, prev_close)
        if is_limit_down:
            return (False, "跌停无法卖出")
        
        # 检查价格是否合理
        limit_up, limit_down = self.calculate_limit_price(symbol, prev_close)
        if price > limit_up:
            return (False, f"价格超过涨停价 {limit_up:.2f}")
        if price < limit_down:
            return (False, f"价格低于跌停价 {limit_down:.2f}")
        
        return (True, "")
    
    def calculate_commission(
        self, 
        price: float, 
        quantity: int, 
        side: str
    ) -> float:
        """
        计算交易手续费
        
        Args:
            price: 价格
            quantity: 数量
            side: 'BUY' 或 'SELL'
        
        Returns:
            float: 手续费总额
        """
        amount = price * quantity
        
        # 佣金（买入和卖出都有）
        commission = amount * config.trading.commission_rate
        commission = max(commission, config.trading.min_commission)
        
        # 印花税（只有卖出时收取）
        stamp_tax = 0
        if side.upper() == 'SELL':
            stamp_tax = amount * config.trading.stamp_tax
        
        total_fee = commission + stamp_tax
        return round(total_fee, 2)
    
    def validate_order(
        self,
        symbol: str,
        side: str,
        price: float,
        quantity: int,
        prev_close: float,
        buy_date: datetime = None,
        current_date: datetime = None
    ) -> Tuple[bool, str]:
        """
        验证订单是否符合规则
        
        Args:
            symbol: 股票代码
            side: 'BUY' 或 'SELL'
            price: 价格
            quantity: 数量
            prev_close: 昨收价
            buy_date: 买入日期（卖出时需要）
            current_date: 当前日期
        
        Returns:
            Tuple[bool, str]: (是否合法, 原因)
        """
        # 检查数量是否为整手
        if quantity % config.trading.min_lot_size != 0:
            return (False, f"数量必须是{config.trading.min_lot_size}的整数倍")
        
        # 检查价格是否符合最小变动单位
        adjusted_price = self.adjust_price_to_tick(price)
        if abs(price - adjusted_price) > 0.001:
            return (False, f"价格必须是{config.trading.price_tick}的整数倍")
        
        # 检查买卖规则
        if side.upper() == 'BUY':
            return self.can_buy(symbol, price, prev_close)
        elif side.upper() == 'SELL':
            if buy_date is None or current_date is None:
                return (False, "卖出需要提供买入日期")
            return self.can_sell(symbol, price, prev_close, buy_date, current_date)
        else:
            return (False, f"未知的交易方向: {side}")


# 全局实例
astock_rules = AStockRules() if config else None
