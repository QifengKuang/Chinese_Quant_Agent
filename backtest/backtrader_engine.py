"""
Backtrader回测引擎 - A股版本
"""

import backtrader as bt
from datetime import datetime
from typing import Optional
from db_init import get_session, Strategy, BacktestResult
from data.apm_data_loader import apm_loader
from trading.astock_rules import astock_rules
from config import config


class AStockCommission(bt.CommInfoBase):
    """
    A股佣金方案
    考虑佣金+印花税
    """
    
    params = (
        ('commission', 0.0003),  # 万三佣金
        ('stamp_tax', 0.001),  # 千一印花税
        ('min_commission', 5.0),  # 最低5元
        ('stocklike', True),
        ('commtype', bt.CommInfoBase.COMM_PERC),
    )
    
    def _getcommission(self, size, price, pseudoexec):
        """计算佣金"""
        amount = abs(size) * price
        
        # 佣金
        commission = amount * self.p.commission
        commission = max(commission, self.p.min_commission)
        
        # 卖出时加印花税
        if size < 0:  # 卖出
            commission += amount * self.p.stamp_tax
        
        return commission


class BacktraderEngine:
    """
    Backtrader回测引擎
    """
    
    def __init__(self, symbol: str):
        self.symbol = symbol
        self.session = get_session()
        
        if not apm_loader:
            raise ValueError("APM数据加载器未初始化")
    
    def run_backtest(self, strategy_id: int) -> Optional[dict]:
        """
        运行回测
        
        Args:
            strategy_id: 策略ID
        
        Returns:
            dict: 回测结果
        """
        # 加载策略
        strategy = self.session.query(Strategy).filter_by(id=strategy_id).first()
        
        if not strategy:
            print(f"❌ 策略 #{strategy_id} 不存在")
            return None
        
        print(f"\n🧪 回测: [{strategy_id}] {strategy.name}")
        print(f"   标的: {self.symbol}")
        
        try:
            # 创建Cerebro
            cerebro = bt.Cerebro()
            
            # 设置初始资金
            initial_cash = config.trading.initial_cash
            cerebro.broker.setcash(initial_cash)
            
            # 设置A股佣金
            cerebro.broker.addcommissioninfo(AStockCommission())
            
            # 加载数据
            data_feed = apm_loader.to_backtrader_feed(
                symbol=self.symbol,
                start_date=config.backtest.start_date.replace('-', ''),
                end_date=config.backtest.end_date.replace('-', '')
            )
            
            if not data_feed:
                print(f"   ⚠️ 无法加载数据")
                return None
            
            cerebro.adddata(data_feed)
            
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
                print(f"   ❌ 未找到策略类")
                return None
            
            cerebro.addstrategy(strategy_class)
            
            # 添加分析器
            cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe')
            cerebro.addanalyzer(bt.analyzers.DrawDown, _name='drawdown')
            cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')
            cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
            
            # 运行回测
            print(f"   🚀 开始回测...")
            results = cerebro.run()
            strat = results[0]
            
            # 获取最终资金
            final_value = cerebro.broker.getvalue()
            
            # 提取分析结果
            sharpe = strat.analyzers.sharpe.get_analysis()
            drawdown = strat.analyzers.drawdown.get_analysis()
            trades = strat.analyzers.trades.get_analysis()
            returns = strat.analyzers.returns.get_analysis()
            
            # 计算指标
            total_return = (final_value - initial_cash) / initial_cash
            sharpe_ratio = sharpe.get('sharperatio', 0) or 0
            max_drawdown = drawdown.get('max', {}).get('drawdown', 0) / 100
            
            total_trades = trades.get('total', {}).get('total', 0)
            winning_trades = trades.get('won', {}).get('total', 0)
            losing_trades = trades.get('lost', {}).get('total', 0)
            win_rate = winning_trades / total_trades if total_trades > 0 else 0
            
            # 打印结果
            print(f"   📊 回测完成")
            print(f"      初始资金: ¥{initial_cash:,.2f}")
            print(f"      最终资金: ¥{final_value:,.2f}")
            print(f"      总收益率: {total_return:.2%}")
            print(f"      夏普比率: {sharpe_ratio:.2f}")
            print(f"      最大回撤: {max_drawdown:.2%}")
            print(f"      交易次数: {total_trades}")
            print(f"      胜率: {win_rate:.2%}")
            
            # 保存结果
            result = BacktestResult(
                strategy_id=strategy_id,
                symbol=self.symbol,
                start_date=datetime.strptime(config.backtest.start_date, "%Y-%m-%d"),
                end_date=datetime.strptime(config.backtest.end_date, "%Y-%m-%d"),
                initial_cash=initial_cash,
                final_value=final_value,
                total_return=total_return,
                sharpe_ratio=sharpe_ratio,
                max_drawdown=max_drawdown,
                total_trades=total_trades,
                winning_trades=winning_trades,
                losing_trades=losing_trades,
                win_rate=win_rate
            )
            
            self.session.add(result)
            
            # 更新策略统计
            strategy.total_trades += total_trades
            strategy.winning_trades += winning_trades
            
            if total_trades > 0:
                # 更新平均指标
                existing_results_count = self.session.query(BacktestResult).filter_by(
                    strategy_id=strategy_id
                ).count()
                
                n = existing_results_count + 1
                strategy.total_return = (strategy.total_return * (n-1) + total_return) / n
                strategy.sharpe_ratio = (strategy.sharpe_ratio * (n-1) + sharpe_ratio) / n
                strategy.max_drawdown = min(strategy.max_drawdown, max_drawdown)
            
            self.session.commit()
            
            return {
                'total_return': total_return,
                'sharpe_ratio': sharpe_ratio,
                'max_drawdown': max_drawdown,
                'trade_count': total_trades,
                'win_rate': win_rate
            }
        
        except Exception as e:
            print(f"   ❌ 回测失败: {e}")
            import traceback
            traceback.print_exc()
            self.session.rollback()
            return None
        
        finally:
            self.session.close()
