"""
APM数据加载器 - 对接国金证券QMT xtquant
"""

import sys
import pandas as pd
from datetime import datetime, timedelta
from typing import Optional, List
import backtrader as bt
from config import config


class APMDataLoader:
    """
    APM数据加载器
    负责从QMT xtquant获取A股行情数据
    """
    
    def __init__(self):
        if not config:
            raise ValueError("配置未初始化")
        
        # 添加QMT路径
        if config.qmt.qmt_path not in sys.path:
            sys.path.append(config.qmt.qmt_path)
        
        try:
            from xtquant import xtdata
            self.xtdata = xtdata
            print(f"✅ 成功连接QMT数据接口")
        except ImportError as e:
            print(f"❌ 无法导入xtquant: {e}")
            print(f"   请确认QMT路径正确: {config.qmt.qmt_path}")
            raise
    
    def download_history(
        self, 
        symbol: str, 
        start_date: str = "20230101",
        end_date: str = "",
        period: str = "1d"
    ) -> bool:
        """
        下载历史数据到本地
        
        Args:
            symbol: 股票代码，如 "600519.SH"
            start_date: 开始日期 "YYYYMMDD"
            end_date: 结束日期 "YYYYMMDD"，空表示今天
            period: 周期 "1d"日线, "1m"分钟线
        
        Returns:
            bool: 是否成功
        """
        try:
            print(f"📥 下载 {symbol} 历史数据...")
            self.xtdata.download_history_data(
                stock_code=symbol,
                period=period,
                start_time=start_date,
                end_time=end_date
            )
            print(f"   ✅ 下载完成")
            return True
        except Exception as e:
            print(f"   ❌ 下载失败: {e}")
            return False
    
    def get_market_data(
        self,
        symbol: str,
        start_date: str = "20230101",
        end_date: str = "",
        period: str = "1d"
    ) -> Optional[pd.DataFrame]:
        """
        获取市场数据
        
        Args:
            symbol: 股票代码
            start_date: 开始日期
            end_date: 结束日期
            period: 周期
        
        Returns:
            DataFrame: OHLCV数据，失败返回None
        """
        try:
            # 先下载数据
            self.download_history(symbol, start_date, end_date, period)
            
            # 获取数据
            data = self.xtdata.get_market_data(
                field_list=[],  # 空列表表示获取所有字段
                stock_list=[symbol],
                period=period,
                start_time=start_date,
                end_time=end_date
            )
            
            if symbol not in data or data[symbol].empty:
                print(f"⚠️ {symbol} 无数据")
                return None
            
            df = data[symbol]
            
            # 重命名列以符合Backtrader要求
            df = df.rename(columns={
                'open': 'Open',
                'high': 'High',
                'low': 'Low',
                'close': 'Close',
                'volume': 'Volume',
                'amount': 'Amount'
            })
            
            # 确保索引是DatetimeIndex
            if not isinstance(df.index, pd.DatetimeIndex):
                # QMT的时间戳格式：20240101000000
                df.index = pd.to_datetime(df.index.astype(str).str[:8], format='%Y%m%d')
            
            # 添加OpenInterest列（Backtrader要求）
            df['OpenInterest'] = 0
            
            print(f"   ✅ 获取 {len(df)} 条数据")
            return df
        
        except Exception as e:
            print(f"❌ 获取数据失败: {e}")
            return None
    
    def get_realtime_data(self, symbols: List[str]) -> dict:
        """
        获取实时行情数据
        
        Args:
            symbols: 股票代码列表
        
        Returns:
            dict: {symbol: {price, volume, ...}}
        """
        try:
            data = self.xtdata.get_full_tick(symbols)
            result = {}
            
            for symbol in symbols:
                if symbol in data:
                    tick = data[symbol]
                    result[symbol] = {
                        'last_price': tick.get('lastPrice', 0),
                        'bid_price': tick.get('bidPrice', [0])[0],
                        'ask_price': tick.get('askPrice', [0])[0],
                        'volume': tick.get('volume', 0),
                        'amount': tick.get('amount', 0),
                        'high': tick.get('high', 0),
                        'low': tick.get('low', 0),
                        'open': tick.get('open', 0),
                    }
            
            return result
        
        except Exception as e:
            print(f"❌ 获取实时数据失败: {e}")
            return {}
    
    def to_backtrader_feed(
        self,
        symbol: str,
        start_date: str = "20230101",
        end_date: str = ""
    ) -> Optional[bt.feeds.PandasData]:
        """
        转换为Backtrader数据源
        
        Args:
            symbol: 股票代码
            start_date: 开始日期
            end_date: 结束日期
        
        Returns:
            bt.feeds.PandasData: Backtrader数据源
        """
        df = self.get_market_data(symbol, start_date, end_date)
        
        if df is None or df.empty:
            return None
        
        # 创建Backtrader数据源
        data_feed = bt.feeds.PandasData(
            dataname=df,
            datetime=None,  # 使用索引作为日期
            open='Open',
            high='High',
            low='Low',
            close='Close',
            volume='Volume',
            openinterest='OpenInterest'
        )
        
        return data_feed
    
    def get_stock_list(self, market: str = "沪深A股") -> List[str]:
        """
        获取股票列表
        
        Args:
            market: 市场名称
        
        Returns:
            List[str]: 股票代码列表
        """
        try:
            stock_list = self.xtdata.get_stock_list_in_sector(market)
            return stock_list
        except Exception as e:
            print(f"❌ 获取股票列表失败: {e}")
            return []
    
    def check_trading_day(self, date: str = None) -> bool:
        """
        检查是否为交易日
        
        Args:
            date: 日期字符串 "YYYYMMDD"，None表示今天
        
        Returns:
            bool: 是否为交易日
        """
        try:
            if date is None:
                date = datetime.now().strftime("%Y%m%d")
            
            trading_days = self.xtdata.get_trading_dates(
                market='SH',
                start_time=date,
                end_time=date
            )
            
            return len(trading_days) > 0
        
        except Exception as e:
            print(f"❌ 检查交易日失败: {e}")
            return False


class APMDataCache:
    """
    数据缓存管理器
    避免重复下载数据
    """
    
    def __init__(self):
        self.cache = {}
        self.cache_time = {}
        self.max_cache_age = 3600  # 1小时
    
    def get(self, key: str) -> Optional[pd.DataFrame]:
        """获取缓存数据"""
        if key in self.cache:
            cache_age = datetime.now().timestamp() - self.cache_time[key]
            if cache_age < self.max_cache_age:
                return self.cache[key]
        return None
    
    def set(self, key: str, data: pd.DataFrame):
        """设置缓存数据"""
        self.cache[key] = data
        self.cache_time[key] = datetime.now().timestamp()
    
    def clear(self):
        """清空缓存"""
        self.cache.clear()
        self.cache_time.clear()


# 全局实例
try:
    apm_loader = APMDataLoader() if config else None
    data_cache = APMDataCache()
except Exception as e:
    print(f"⚠️ APM数据加载器初始化失败: {e}")
    apm_loader = None
    data_cache = None
