"""
影子交易运行器 - A股版本
不实际下单，只记录交易和持仓
"""

import time
from datetime import datetime
from typing import List, Optional, Dict
import backtrader as bt
from db_init import get_session, Strategy, StrategyStatus, Trade, Position, Account
from data.apm_data_loader import apm_loader
from trading.astock_rules import astock_rules
from config import config


class ShadowRunner:
    """
    影子交易运行器
    在真实市场数据上运行策略，但不实际下单
    """
    
    def __init__(self):
        self.session = get_session()
        
        # 初始化影子账户
        self.account = self._get_or_create_account()
        
        print(f"✅ 影子交易运行器初始化")
        print(f"   账户余额: ¥{self.account.cash:,.2f}")
    
    def _get_or_create_account(self) -> Account:
        """获取或创建影子账户"""
        account = self.session.query(Account).filter_by(account_type='SHADOW').first()
        
        if not account:
            account = Account(
                account_type='SHADOW',
                cash=config.trading.initial_cash,
                total_value=config.trading.initial_cash
            )
            self.session.add(account)
            self.session.commit()
        
        return account
    
    def load_active_strategies(self) -> List[Strategy]:
        """加载活跃策略"""
        strategies = self.session.query(Strategy).filter(
            Strategy.status.in_([StrategyStatus.ACTIVE, StrategyStatus.SHADOW]),
            Strategy.model_version == "2.1-astock"
        ).all()
        
        return strategies
    
    def generate_signals(self, strategy: Strategy, symbols: List[str]) -> List[Dict]:
        """
        为策略生成交易信号
        
        Args:
            strategy: 策略对象
            symbols: 股票代码列表
        
        Returns:
            List[Dict]: 信号列表
        """
        signals = []
        
        try:
            # 动态加载策略类
            code = strategy.code_content
            local_vars = {'bt': bt}
            exec(code, local_vars)
            
            # 查找策略类
            strategy_class = None
            for name, obj in local_vars.items():
                if (isinstance(obj, type) and 
                    issubclass(obj, bt.Strategy) and 
                    obj is not bt.Strategy):
                    strategy_class = obj
                    break
            
            if not strategy_class:
                return signals
            
            # 对每个股票运行策略
            for symbol in symbols[:3]:  # 限制每个策略最多3个股票
                # 获取历史数据
                data_feed = apm_loader.to_backtrader_feed(
                    symbol=symbol,
                    start_date=(datetime.now().replace(month=datetime.now().month-3)).strftime("%Y%m%d"),
                    end_date=datetime.now().strftime("%Y%m%d")
                )
                
                if not data_feed:
                    continue
                
                # 创建Cerebro并运行
                cerebro = bt.Cerebro()
                cerebro.adddata(data_feed)
                cerebro.addstrategy(strategy_class)
                
                # 运行策略
                results = cerebro.run()
                
                # 这里简化处理：检查最后一个bar的状态
                # 实际应该从策略中提取信号
                # 暂时返回空信号列表
        
        except Exception as e:
            print(f"   ⚠️ 生成信号失败: {e}")
        
        return signals
    
    def execute_signal(self, strategy: Strategy, signal: Dict):
        """
        执行交易信号
        
        Args:
            strategy: 策略对象
            signal: 信号字典 {'symbol': 'xxx', 'side': 'BUY/SELL', 'quantity': 100, 'price': 10.0}
        """
        symbol = signal['symbol']
        side = signal['side']
        quantity = signal['quantity']
        price = signal['price']
        
        # 检查持仓
        position = self.session.query(Position).filter_by(
            strategy_id=strategy.id,
            symbol=symbol,
            trade_type='SHADOW'
        ).first()
        
        # 获取昨收价（用于涨跌停检查）
        realtime_data = apm_loader.get_realtime_data([symbol])
        if symbol not in realtime_data:
            print(f"   ⚠️ 无法获取{symbol}实时数据")
            return
        
        market_data = realtime_data[symbol]
        prev_close = market_data.get('open', price)  # 简化处理
        
        # 验证订单
        if side == 'BUY':
            can_trade, reason = astock_rules.can_buy(symbol, price, prev_close)
        else:
            if not position:
                print(f"   ⚠️ 无持仓，无法卖出")
                return
            
            can_trade, reason = astock_rules.can_sell(
                symbol, price, prev_close,
                position.buy_date, datetime.now()
            )
        
        if not can_trade:
            print(f"   ⛔ 订单被拒绝: {reason}")
            return
        
        # 计算手续费
        commission = astock_rules.calculate_commission(price, quantity, side)
        
        # 执行交易
        if side == 'BUY':
            cost = price * quantity + commission
            
            if self.account.cash < cost:
                print(f"   ⚠️ 资金不足")
                return
            
            # 扣除资金
            self.account.cash -= cost
            
            # 创建或更新持仓
            if position:
                # 计算新的平均成本
                total_quantity = position.quantity + quantity
                total_cost = position.avg_price * position.quantity + price * quantity
                position.quantity = total_quantity
                position.avg_price = total_cost / total_quantity
            else:
                position = Position(
                    strategy_id=strategy.id,
                    symbol=symbol,
                    quantity=quantity,
                    avg_price=price,
                    current_price=price,
                    trade_type='SHADOW',
                    buy_date=datetime.now()
                )
                self.session.add(position)
            
            print(f"   ✅ 买入: {symbol} {quantity}股 @¥{price:.2f} 手续费¥{commission:.2f}")
        
        else:  # SELL
            if position.quantity < quantity:
                print(f"   ⚠️ 持仓不足")
                return
            
            # 增加资金
            revenue = price * quantity - commission
            self.account.cash += revenue
            
            # 更新持仓
            position.quantity -= quantity
            
            # 计算已实现盈亏
            pnl = (price - position.avg_price) * quantity - commission
            position.realized_pnl += pnl
            
            if position.quantity == 0:
                self.session.delete(position)
            
            print(f"   ✅ 卖出: {symbol} {quantity}股 @¥{price:.2f} 盈亏¥{pnl:.2f}")
        
        # 记录交易
        trade = Trade(
            strategy_id=strategy.id,
            symbol=symbol,
            side=side,
            quantity=quantity,
            price=price,
            commission=commission,
            trade_type='SHADOW'
        )
        self.session.add(trade)
        
        # 提交
        self.session.commit()
    
    def update_positions(self):
        """更新所有持仓的当前价格"""
        positions = self.session.query(Position).filter_by(trade_type='SHADOW').all()
        
        if not positions:
            return
        
        symbols = list(set(p.symbol for p in positions))
        realtime_data = apm_loader.get_realtime_data(symbols)
        
        for position in positions:
            if position.symbol in realtime_data:
                current_price = realtime_data[position.symbol].get('last_price', position.current_price)
                position.current_price = current_price
                position.unrealized_pnl = (current_price - position.avg_price) * position.quantity
        
        self.session.commit()
    
    def run_once(self):
        """运行一次影子交易"""
        print(f"\n{'='*60}")
        print(f"🚀 影子交易运行 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*60}\n")
        
        # 检查是否在交易时间
        if not astock_rules.is_trading_time():
            print("⚠️ 当前不在交易时间")
            return
        
        # 加载策略
        strategies = self.load_active_strategies()
        
        if not strategies:
            print("⚠️ 无活跃策略")
            return
        
        print(f"📋 活跃策略: {len(strategies)}个\n")
        
        # 为每个策略生成和执行信号
        for strategy in strategies:
            print(f"🔍 策略: [{strategy.id}] {strategy.name[:40]}")
            
            signals = self.generate_signals(strategy, config.trading.symbols[:10])
            
            if signals:
                print(f"   📬 信号数: {len(signals)}")
                for signal in signals:
                    self.execute_signal(strategy, signal)
            else:
                print(f"   📭 无信号")
        
        # 更新持仓
        print(f"\n📊 更新持仓...")
        self.update_positions()
        
        # 打印账户摘要
        self._print_summary()
        
        print(f"\n✅ 运行完成\n")
    
    def run_loop(self, interval: int = 300):
        """
        循环运行影子交易
        
        Args:
            interval: 运行间隔（秒）
        """
        print(f"🔄 开始循环运行，间隔{interval}秒")
        print(f"   按Ctrl+C停止\n")
        
        try:
            while True:
                self.run_once()
                
                print(f"⏰ 等待{interval}秒...")
                time.sleep(interval)
        
        except KeyboardInterrupt:
            print(f"\n\n🛑 收到停止信号")
            self._print_summary()
            print(f"\n👋 影子交易已停止")
    
    def _print_summary(self):
        """打印账户摘要"""
        # 更新市值
        positions = self.session.query(Position).filter_by(trade_type='SHADOW').all()
        market_value = sum(p.current_price * p.quantity for p in positions)
        
        self.account.market_value = market_value
        self.account.total_value = self.account.cash + market_value
        self.session.commit()
        
        print(f"\n{'='*60}")
        print(f"💰 账户摘要")
        print(f"{'='*60}")
        print(f"现金: ¥{self.account.cash:,.2f}")
        print(f"市值: ¥{market_value:,.2f}")
        print(f"总资产: ¥{self.account.total_value:,.2f}")
        print(f"盈亏: ¥{self.account.total_value - config.trading.initial_cash:,.2f}")
        print(f"持仓数: {len(positions)}")
        print(f"{'='*60}")
