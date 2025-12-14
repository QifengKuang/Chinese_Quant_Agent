"""
APM模拟盘交易执行器
对接国金证券QMT模拟盘进行真实模拟交易
"""

import sys
from datetime import datetime
from typing import Optional, List
from db_init import get_session, Strategy, Trade, Position, Account
from config import config


class APMSimulator:
    """
    APM模拟盘交易执行器
    直接对接国金证券QMT的模拟盘进行交易
    """
    
    def __init__(self):
        if not config.qmt.enable_apm_simulation:
            raise ValueError("APM模拟盘未启用，请在.env中设置ENABLE_APM_SIMULATION=true")
        
        # 添加QMT路径
        if config.qmt.qmt_path not in sys.path:
            sys.path.append(config.qmt.qmt_path)
        
        try:
            from xtquant import xttrader
            self.xttrader = xttrader
            
            # 连接QMT
            self.trader = xttrader.XtQuantTrader(config.qmt.qmt_path)
            
            # 连接账户
            self.account_id = config.qmt.account_id
            if not self.account_id:
                raise ValueError("未配置QMT账户ID")
            
            # 连接回调
            self.trader.start()
            connect_result = self.trader.connect()
            
            if connect_result != 0:
                raise ValueError(f"连接QMT失败，错误码: {connect_result}")
            
            print(f"✅ 成功连接QMT模拟盘")
            print(f"   账户: {self.account_id}")
            
        except ImportError as e:
            print(f"❌ 无法导入xtquant: {e}")
            raise
        
        self.session = get_session()
        self.account = self._get_or_create_account()
    
    def _get_or_create_account(self) -> Account:
        """获取或创建APM账户"""
        account = self.session.query(Account).filter_by(account_type='APM_SIM').first()
        
        if not account:
            account = Account(
                account_type='APM_SIM',
                cash=config.trading.initial_cash,
                total_value=config.trading.initial_cash
            )
            self.session.add(account)
            self.session.commit()
        
        return account
    
    def get_account_info(self) -> dict:
        """获取账户信息"""
        try:
            account_info = self.trader.query_stock_asset(self.account_id)
            
            return {
                'cash': account_info.cash,
                'market_value': account_info.market_value,
                'total_value': account_info.total_assets,
                'frozen_cash': account_info.frozen_cash
            }
        
        except Exception as e:
            print(f"❌ 获取账户信息失败: {e}")
            return {}
    
    def get_positions(self) -> List[dict]:
        """获取持仓列表"""
        try:
            positions = self.trader.query_stock_positions(self.account_id)
            
            result = []
            for pos in positions:
                result.append({
                    'symbol': pos.stock_code,
                    'quantity': pos.volume,
                    'available': pos.can_use_volume,
                    'avg_price': pos.avg_price,
                    'current_price': pos.last_price,
                    'pnl': pos.unrealized_pnl
                })
            
            return result
        
        except Exception as e:
            print(f"❌ 获取持仓失败: {e}")
            return []
    
    def buy(
        self, 
        symbol: str, 
        price: float, 
        quantity: int,
        strategy_id: int
    ) -> Optional[str]:
        """
        买入股票
        
        Args:
            symbol: 股票代码
            price: 价格
            quantity: 数量
            strategy_id: 策略ID
        
        Returns:
            str: 订单号，失败返回None
        """
        try:
            print(f"📤 提交买单: {symbol} {quantity}股 @¥{price:.2f}")
            
            # 提交订单
            order_id = self.trader.order_stock(
                account=self.account_id,
                stock_code=symbol,
                order_type=self.xttrader.XT_STOCK_BUY,
                order_volume=quantity,
                price_type=self.xttrader.FIX_PRICE,
                price=price
            )
            
            if order_id <= 0:
                print(f"   ❌ 买单提交失败")
                return None
            
            print(f"   ✅ 买单已提交，订单号: {order_id}")
            
            # 记录到数据库
            trade = Trade(
                strategy_id=strategy_id,
                symbol=symbol,
                side='BUY',
                quantity=quantity,
                price=price,
                trade_type='APM_SIM',
                note=f"订单号:{order_id}"
            )
            self.session.add(trade)
            self.session.commit()
            
            return str(order_id)
        
        except Exception as e:
            print(f"   ❌ 买入失败: {e}")
            return None
    
    def sell(
        self, 
        symbol: str, 
        price: float, 
        quantity: int,
        strategy_id: int
    ) -> Optional[str]:
        """
        卖出股票
        
        Args:
            symbol: 股票代码
            price: 价格
            quantity: 数量
            strategy_id: 策略ID
        
        Returns:
            str: 订单号，失败返回None
        """
        try:
            print(f"📤 提交卖单: {symbol} {quantity}股 @¥{price:.2f}")
            
            # 提交订单
            order_id = self.trader.order_stock(
                account=self.account_id,
                stock_code=symbol,
                order_type=self.xttrader.XT_STOCK_SELL,
                order_volume=quantity,
                price_type=self.xttrader.FIX_PRICE,
                price=price
            )
            
            if order_id <= 0:
                print(f"   ❌ 卖单提交失败")
                return None
            
            print(f"   ✅ 卖单已提交，订单号: {order_id}")
            
            # 记录到数据库
            trade = Trade(
                strategy_id=strategy_id,
                symbol=symbol,
                side='SELL',
                quantity=quantity,
                price=price,
                trade_type='APM_SIM',
                note=f"订单号:{order_id}"
            )
            self.session.add(trade)
            self.session.commit()
            
            return str(order_id)
        
        except Exception as e:
            print(f"   ❌ 卖出失败: {e}")
            return None
    
    def cancel_order(self, order_id: str) -> bool:
        """撤销订单"""
        try:
            result = self.trader.cancel_order_stock(self.account_id, int(order_id))
            
            if result == 0:
                print(f"✅ 订单{order_id}已撤销")
                return True
            else:
                print(f"❌ 订单{order_id}撤销失败")
                return False
        
        except Exception as e:
            print(f"❌ 撤销订单失败: {e}")
            return False
    
    def sync_positions(self):
        """同步持仓到数据库"""
        positions = self.get_positions()
        
        # 清空旧持仓
        self.session.query(Position).filter_by(trade_type='APM_SIM').delete()
        
        # 添加新持仓
        for pos in positions:
            position = Position(
                strategy_id=0,  # APM持仓不关联具体策略
                symbol=pos['symbol'],
                quantity=pos['quantity'],
                avg_price=pos['avg_price'],
                current_price=pos['current_price'],
                unrealized_pnl=pos['pnl'],
                trade_type='APM_SIM',
                buy_date=datetime.now()
            )
            self.session.add(position)
        
        self.session.commit()
        print(f"✅ 持仓同步完成，共{len(positions)}个")
    
    def sync_account(self):
        """同步账户信息"""
        info = self.get_account_info()
        
        if info:
            self.account.cash = info['cash']
            self.account.market_value = info['market_value']
            self.account.total_value = info['total_value']
            self.session.commit()
            
            print(f"✅ 账户同步完成")
            print(f"   现金: ¥{info['cash']:,.2f}")
            print(f"   市值: ¥{info['market_value']:,.2f}")
            print(f"   总资产: ¥{info['total_value']:,.2f}")
    
    def disconnect(self):
        """断开连接"""
        try:
            self.trader.stop()
            print("✅ 已断开QMT连接")
        except:
            pass
        
        self.session.close()
    
    def __del__(self):
        """析构函数"""
        self.disconnect()


def test_apm_connection():
    """测试APM连接"""
    try:
        simulator = APMSimulator()
        
        print("\n🧪 测试APM模拟盘连接...")
        
        # 获取账户信息
        simulator.sync_account()
        
        # 获取持仓
        simulator.sync_positions()
        
        print("\n✅ APM模拟盘测试通过")
        
        simulator.disconnect()
    
    except Exception as e:
        print(f"\n❌ APM模拟盘测试失败: {e}")


if __name__ == "__main__":
    test_apm_connection()
