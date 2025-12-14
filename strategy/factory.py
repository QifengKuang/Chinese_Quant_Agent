"""
策略工厂 - 使用LLM生成A股量化策略
"""

import random
from datetime import datetime
from typing import List
from db_init import get_session, Strategy, StrategyStatus
from core.llm_client import llm_client
from config import config


class StrategyFactory:
    """
    策略工厂
    使用Claude Sonnet 4.5生成Backtrader策略
    """
    
    def __init__(self):
        self.session = get_session()
        
        if not llm_client:
            raise ValueError("LLM客户端未初始化")
        
        print(f"✅ 策略工厂初始化成功")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.session.close()
    
    def generate_strategy(self, idea: dict) -> int:
        """
        生成单个策略
        
        Args:
            idea: 策略想法字典 {"topic": "...", "type": "..."}
        
        Returns:
            int: 策略ID
        """
        topic = idea['topic']
        strategy_type = idea['type']
        
        print(f"\n{'='*60}")
        print(f"🎨 生成策略: {topic}")
        print(f"   类型: {strategy_type}")
        
        try:
            # 使用LLM生成策略代码
            code = llm_client.generate_strategy(
                strategy_idea=topic,
                strategy_type=strategy_type,
                context="这是A股市场策略，需要考虑T+1、涨跌停等特殊规则"
            )
            
            # 验证代码
            if not self._validate_code(code):
                print(f"   ❌ 代码验证失败")
                return None
            
            # 保存到数据库
            strategy = Strategy(
                name=topic,
                code_content=code,
                strategy_type=strategy_type,
                model_version="2.1-astock",
                status=StrategyStatus.INCUBATOR
            )
            
            self.session.add(strategy)
            self.session.commit()
            
            print(f"   ✅ 策略ID: {strategy.id}")
            print(f"   📝 代码长度: {len(code)} 字符")
            
            return strategy.id
        
        except Exception as e:
            print(f"   ❌ 生成失败: {e}")
            self.session.rollback()
            return None
    
    def _validate_code(self, code: str) -> bool:
        """
        验证策略代码
        
        Args:
            code: 策略代码
        
        Returns:
            bool: 是否有效
        """
        # 检查必要的导入
        if 'import backtrader' not in code and 'import bt' not in code:
            print("   ⚠️ 缺少backtrader导入")
            return False
        
        # 检查必要的类定义
        if 'class' not in code:
            print("   ⚠️ 缺少策略类定义")
            return False
        
        # 检查必要的方法
        if '__init__' not in code or 'next' not in code:
            print("   ⚠️ 缺少必要方法")
            return False
        
        # 尝试编译代码
        try:
            compile(code, '<string>', 'exec')
        except SyntaxError as e:
            print(f"   ⚠️ 语法错误: {e}")
            return False
        
        return True
    
    def generate_batch(self, count: int = 5) -> List[int]:
        """
        批量生成策略
        
        Args:
            count: 生成数量
        
        Returns:
            List[int]: 策略ID列表
        """
        print(f"\n🏭 策略工厂启动")
        print(f"   目标: 生成 {count} 个A股量化策略")
        print(f"   模型: {config.llm.model}")
        print(f"{'='*60}\n")
        
        # 随机选择策略想法
        ideas = random.sample(
            config.factory.strategy_ideas,
            min(count, len(config.factory.strategy_ideas))
        )
        
        strategy_ids = []
        success_count = 0
        
        for i, idea in enumerate(ideas, 1):
            print(f"\n进度: [{i}/{len(ideas)}]")
            
            strategy_id = self.generate_strategy(idea)
            
            if strategy_id:
                strategy_ids.append(strategy_id)
                success_count += 1
        
        print(f"\n{'='*60}")
        print(f"✅ 策略生成完成")
        print(f"   成功: {success_count}/{len(ideas)}")
        print(f"   成功率: {success_count/len(ideas)*100:.1f}%")
        print(f"{'='*60}\n")
        
        return strategy_ids
