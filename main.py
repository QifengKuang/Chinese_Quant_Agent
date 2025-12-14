"""
A股量化智能体 v2.1 - 主入口
基于Backtrader + APM数据 + 国金证券
"""

import sys
import random
from strategy.factory import StrategyFactory
from strategy.darwin import DarwinSelector
from backtest.backtrader_engine import BacktraderEngine
from execution.shadow_runner import ShadowRunner
from execution.apm_simulator import APMSimulator
from db_init import get_session, Strategy, StrategyStatus, init_db
from config import config


def cmd_generate(count: int = 5):
    """生成策略"""
    print(f"\n🎨 生成{count}个A股量化策略...")
    
    with StrategyFactory() as factory:
        strategy_ids = factory.generate_batch(count)
        print(f"\n✅ 生成完成，共 {len(strategy_ids)} 个策略")
        return strategy_ids


def cmd_backtest():
    """回测所有孵化中的策略"""
    print("\n🧪 [回测引擎] 启动")
    print("=" * 60)
    
    session = get_session()
    
    # 获取所有孵化中的策略
    strategies = session.query(Strategy).filter_by(
        status=StrategyStatus.INCUBATOR,
        model_version="2.1-astock"
    ).all()
    
    if not strategies:
        print("⚠️ 没有需要回测的策略")
        session.close()
        return
    
    print(f"📊 待回测策略数: {len(strategies)}")
    
    # 随机选择测试股票
    test_symbols = random.sample(
        config.trading.symbols,
        min(config.backtest.test_symbols_count, len(config.trading.symbols))
    )
    print(f"📈 测试股票: {', '.join(test_symbols)}\n")
    
    # 对每个策略测试多个标的
    total_tests = 0
    for strategy in strategies:
        print(f"\n📊 测试: [{strategy.id}] {strategy.name}")
        
        for symbol in test_symbols:
            try:
                engine = BacktraderEngine(symbol)
                result = engine.run_backtest(strategy.id)
                if result:
                    total_tests += 1
            except Exception as e:
                print(f"   ❌ {symbol}: {e}")
                continue
    
    print(f"\n✅ 回测完成，共 {total_tests} 次测试")
    session.close()


def cmd_darwin():
    """达尔文选择"""
    with DarwinSelector() as selector:
        result = selector.run()
        return result


def cmd_report():
    """查看策略报告"""
    session = get_session()
    
    print("\n" + "=" * 60)
    print("📊 A股量化智能体 v2.1 报告")
    print("=" * 60)
    
    # 统计各状态策略数
    print("\n【策略池状态】")
    for status in StrategyStatus:
        count = session.query(Strategy).filter_by(
            status=status,
            model_version="2.1-astock"
        ).count()
        
        emoji = {
            StrategyStatus.INCUBATOR: "🥒",
            StrategyStatus.ACTIVE: "✅",
            StrategyStatus.SHADOW: "👻",
            StrategyStatus.APM_SIM: "🎮",
            StrategyStatus.RETIRED: "💀"
        }[status]
        
        print(f"   {emoji} {status.value}: {count}")
    
    # Top 5 活跃策略
    print("\n【Top 5 活跃策略】")
    active_strategies = session.query(Strategy).filter_by(
        status=StrategyStatus.ACTIVE,
        model_version="2.1-astock"
    ).order_by(Strategy.score.desc()).limit(5).all()
    
    if active_strategies:
        for s in active_strategies:
            print(f"   [{s.id}] {s.name[:40]} | 分数: {s.score:.2f}")
    else:
        print("   （暂无活跃策略）")
    
    # 最近淘汰
    print("\n【最近淘汰】")
    retired = session.query(Strategy).filter_by(
        status=StrategyStatus.RETIRED,
        model_version="2.1-astock"
    ).order_by(Strategy.retired_at.desc()).limit(3).all()
    
    if retired:
        for s in retired:
            name = s.name[:30] + "..." if len(s.name) > 30 else s.name
            print(f"   💀 [{s.id}] {name} | {s.retired_reason}")
    else:
        print("   （暂无淘汰记录）")
    
    print("\n" + "=" * 60)
    session.close()


def cmd_shadow(loop: int = None):
    """运行影子交易"""
    runner = ShadowRunner()
    
    if loop:
        runner.run_loop(interval=loop)
    else:
        runner.run_once()


def cmd_apm(action: str = 'sync'):
    """APM模拟盘操作"""
    if not config.qmt.enable_apm_simulation:
        print("⚠️ APM模拟盘未启用")
        print("请在.env文件中设置：ENABLE_APM_SIMULATION=true")
        return
    
    try:
        simulator = APMSimulator()
        
        if action == 'sync':
            print("\n📊 同步APM模拟盘...")
            simulator.sync_account()
            simulator.sync_positions()
        
        elif action == 'test':
            print("\n🧪 测试APM连接...")
            simulator.sync_account()
            simulator.sync_positions()
            print("\n✅ 连接测试通过")
        
        else:
            print(f"❌ 未知操作: {action}")
        
        simulator.disconnect()
    
    except Exception as e:
        print(f"❌ APM操作失败: {e}")


def cmd_daily(count: int = 5):
    """每日全流程"""
    print("\n🌅 [每日流程] 启动\n")
    
    # 1. 生成策略
    print("步骤 1/4: 生成策略")
    cmd_generate(count)
    
    # 2. 回测
    print("\n步骤 2/4: 回测验证")
    cmd_backtest()
    
    # 3. 达尔文选择
    print("\n步骤 3/4: 达尔文选择")
    cmd_darwin()
    
    # 4. 报告
    print("\n步骤 4/4: 查看报告")
    cmd_report()
    
    print("\n✅ 每日流程完成")


def cmd_init():
    """初始化数据库"""
    print("\n🚀 初始化A股量化智能体...")
    
    # 验证配置
    if config:
        config.validate()
    
    # 初始化数据库
    init_db()
    
    # 初始化账户
    from db_init import init_shadow_account, init_apm_account
    init_shadow_account()
    
    if config.qmt.enable_apm_simulation:
        init_apm_account()
    
    print("\n✅ 初始化完成！")
    print("\n📚 快速开始：")
    print("   1. python main.py generate 5  # 生成5个策略")
    print("   2. python main.py backtest     # 回测验证")
    print("   3. python main.py darwin       # 达尔文选择")
    print("   4. python main.py shadow       # 运行影子交易")


def show_help():
    """显示帮助信息"""
    print("""
╔═══════════════════════════════════════════════════════════╗
║        A股量化智能体 v2.1 - 家族量化交易系统              ║
╚═══════════════════════════════════════════════════════════╝

🚀 快速开始:
    python main.py init              # 首次使用：初始化系统
    python main.py daily 5           # 每日全流程（生成→回测→选择→报告）

📋 核心命令:
    python main.py generate [count]  # 生成N个策略（默认5个）
    python main.py backtest          # 回测所有孵化中的策略
    python main.py darwin            # 达尔文选择（淘汰/晋升）
    python main.py report            # 查看策略报告

🎮 影子交易 (第一层验证):
    python main.py shadow            # 单次运行影子交易
    python main.py shadow --loop 300 # 每5分钟运行一次

🏦 APM模拟盘 (第二层验证):
    python main.py apm sync          # 同步APM模拟盘数据
    python main.py apm test          # 测试APM连接

📊 使用流程:
    1. 初始化系统
       python main.py init
    
    2. 生成策略
       python main.py generate 10
    
    3. 回测验证
       python main.py backtest
    
    4. 达尔文选择
       python main.py darwin
    
    5. 影子交易验证
       python main.py shadow --loop 300
    
    6. (可选) APM模拟盘验证
       python main.py apm sync

🆕 v2.1特性:
    - ✅ Claude Sonnet 4.5驱动策略生成
    - ✅ OpenRouter API接口
    - ✅ APM实时数据对接
    - ✅ A股交易规则完整支持（T+1、涨跌停）
    - ✅ 双层验证机制（影子交易+APM模拟盘）
    - ✅ 国金证券QMT集成

📚 文档:
    README.md - 完整使用文档
    .env.example - 环境变量配置示例
    """)


def main():
    if len(sys.argv) < 2:
        show_help()
        return
    
    command = sys.argv[1].lower()
    
    try:
        if command == "init":
            cmd_init()
        
        elif command == "generate":
            count = int(sys.argv[2]) if len(sys.argv) > 2 else 5
            cmd_generate(count)
        
        elif command == "backtest":
            cmd_backtest()
        
        elif command == "darwin":
            cmd_darwin()
        
        elif command == "shadow":
            loop = None
            if len(sys.argv) > 2 and sys.argv[2] == "--loop":
                loop = int(sys.argv[3]) if len(sys.argv) > 3 else 300
            cmd_shadow(loop=loop)
        
        elif command == "apm":
            action = sys.argv[2] if len(sys.argv) > 2 else 'sync'
            cmd_apm(action)
        
        elif command == "report":
            cmd_report()
        
        elif command == "daily":
            count = int(sys.argv[2]) if len(sys.argv) > 2 else 5
            cmd_daily(count)
        
        elif command in ["help", "-h", "--help"]:
            show_help()
        
        else:
            print(f"❌ 未知命令: {command}")
            print("运行 'python main.py help' 查看帮助")
    
    except Exception as e:
        print(f"❌ 执行失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
