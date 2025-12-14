"""
达尔文选择器 - 策略优胜劣汰
"""

from datetime import datetime
from db_init import get_session, Strategy, StrategyStatus
from config import config


class DarwinSelector:
    """
    达尔文选择器
    根据回测表现淘汰差策略，晋升好策略
    """
    
    def __init__(self):
        self.session = get_session()
        self.darwin_config = config.darwin
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.session.close()
    
    def run(self):
        """执行达尔文选择"""
        print(f"\n🧬 达尔文选择启动")
        print(f"{'='*60}\n")
        
        eliminated = self._eliminate_weak()
        promoted = self._promote_strong()
        
        print(f"\n{'='*60}")
        print(f"✅ 达尔文选择完成")
        print(f"   淘汰: {eliminated} 个策略")
        print(f"   晋升: {promoted} 个策略")
        print(f"{'='*60}\n")
        
        return {
            'eliminated': eliminated,
            'promoted': promoted
        }
    
    def _eliminate_weak(self) -> int:
        """淘汰表现差的策略"""
        print("🔍 检查需要淘汰的策略...")
        
        # 获取孵化中的策略
        strategies = self.session.query(Strategy).filter_by(
            status=StrategyStatus.INCUBATOR,
            model_version="2.1-astock"
        ).all()
        
        eliminated_count = 0
        
        for strategy in strategies:
            # 至少要有足够的交易记录
            if strategy.total_trades < self.darwin_config.min_trades:
                continue
            
            # 检查淘汰条件
            should_eliminate = False
            reason = ""
            
            # 1. 平均收益率太低
            if strategy.total_return < self.darwin_config.min_avg_return:
                should_eliminate = True
                reason = f"平均收益率过低 ({strategy.total_return:.2%})"
            
            # 2. 最大回撤太大
            elif strategy.max_drawdown < self.darwin_config.max_drawdown_limit:
                should_eliminate = True
                reason = f"最大回撤过大 ({strategy.max_drawdown:.2%})"
            
            # 3. 夏普比率太低
            elif strategy.sharpe_ratio < self.darwin_config.min_sharpe:
                should_eliminate = True
                reason = f"夏普比率过低 ({strategy.sharpe_ratio:.2f})"
            
            if should_eliminate:
                strategy.status = StrategyStatus.RETIRED
                strategy.retired_at = datetime.now()
                strategy.retired_reason = reason
                
                print(f"   💀 淘汰: [{strategy.id}] {strategy.name[:30]}")
                print(f"      原因: {reason}")
                
                eliminated_count += 1
        
        self.session.commit()
        
        if eliminated_count == 0:
            print("   ✅ 无需淘汰")
        
        return eliminated_count
    
    def _promote_strong(self) -> int:
        """晋升表现好的策略"""
        print(f"\n🔍 检查可以晋升的策略...")
        
        # 获取孵化中的策略
        strategies = self.session.query(Strategy).filter_by(
            status=StrategyStatus.INCUBATOR,
            model_version="2.1-astock"
        ).all()
        
        promoted_count = 0
        
        for strategy in strategies:
            # 至少要有足够的交易记录
            if strategy.total_trades < self.darwin_config.active_min_trades:
                continue
            
            # 检查晋升条件（所有条件都要满足）
            can_promote = True
            
            # 1. 夏普比率足够高
            if strategy.sharpe_ratio < self.darwin_config.active_min_sharpe:
                can_promote = False
            
            # 2. 平均收益率足够高
            if strategy.total_return < self.darwin_config.active_min_return:
                can_promote = False
            
            # 3. 最大回撤在可接受范围
            if strategy.max_drawdown < self.darwin_config.active_max_drawdown:
                can_promote = False
            
            if can_promote:
                strategy.status = StrategyStatus.ACTIVE
                
                # 计算综合得分
                score = (
                    strategy.total_return * 0.4 +
                    strategy.sharpe_ratio * 0.3 +
                    abs(strategy.max_drawdown) * (-0.3)
                )
                strategy.score = score
                
                print(f"   ⭐ 晋升: [{strategy.id}] {strategy.name[:30]}")
                print(f"      收益率: {strategy.total_return:.2%}")
                print(f"      夏普比率: {strategy.sharpe_ratio:.2f}")
                print(f"      最大回撤: {strategy.max_drawdown:.2%}")
                print(f"      综合得分: {score:.2f}")
                
                promoted_count += 1
        
        self.session.commit()
        
        if promoted_count == 0:
            print("   ✅ 暂无符合晋升条件的策略")
        
        return promoted_count
