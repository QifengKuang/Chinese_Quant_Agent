"""
LLM客户端 - OpenRouter + Claude Sonnet 4.5
"""

from openai import OpenAI
from typing import Optional, List, Dict
from config import config


class LLMClient:
    """
    OpenRouter LLM客户端
    使用OpenAI SDK兼容接口调用Claude Sonnet 4.5
    """
    
    def __init__(self):
        if not config:
            raise ValueError("配置未初始化，请检查.env文件")
        
        self.client = OpenAI(
            api_key=config.llm.api_key,
            base_url=config.llm.base_url
        )
        self.model = config.llm.model
        self.temperature = config.llm.temperature
        self.max_tokens = config.llm.max_tokens
        
        print(f"✅ LLM客户端初始化成功")
        print(f"   模型: {self.model}")
        print(f"   API: {config.llm.base_url}")
    
    def chat(
        self, 
        messages: List[Dict[str, str]], 
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stream: bool = False
    ) -> str:
        """
        发送聊天请求
        
        Args:
            messages: 消息列表 [{"role": "user", "content": "..."}]
            temperature: 温度参数，None则使用默认值
            max_tokens: 最大token数，None则使用默认值
            stream: 是否流式输出
        
        Returns:
            str: AI回复内容
        """
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature or self.temperature,
                max_tokens=max_tokens or self.max_tokens,
                stream=stream
            )
            
            if stream:
                # 流式输出
                full_content = ""
                for chunk in response:
                    if chunk.choices[0].delta.content:
                        content = chunk.choices[0].delta.content
                        print(content, end="", flush=True)
                        full_content += content
                print()  # 换行
                return full_content
            else:
                return response.choices[0].message.content
        
        except Exception as e:
            print(f"❌ LLM请求失败: {e}")
            raise
    
    def generate_strategy(
        self, 
        strategy_idea: str, 
        strategy_type: str,
        context: str = ""
    ) -> str:
        """
        生成量化策略代码
        
        Args:
            strategy_idea: 策略想法
            strategy_type: 策略类型
            context: 额外上下文
        
        Returns:
            str: 策略代码
        """
        system_prompt = """你是一个专业的A股量化交易策略开发专家，精通：
1. Backtrader框架
2. A股交易规则（T+1、涨跌停、竞价规则等）
3. 技术指标和量化策略
4. Python编程

你的任务是根据策略想法生成完整的Backtrader策略代码。

【重要规则】
1. 只使用Backtrader内置指标，不要编造不存在的API
2. 策略必须继承bt.Strategy
3. 必须实现__init__和next方法
4. 考虑A股T+1规则：今天买入的股票明天才能卖出
5. 考虑涨跌停：检查价格是否在涨跌停限制内
6. 使用self.buy()和self.sell()下单
7. 代码要简洁、可运行、专业

【输出格式】
只输出Python代码，不要任何解释。代码格式：

```python
import backtrader as bt

class YourStrategyName(bt.Strategy):
    params = (
        # 参数定义
    )
    
    def __init__(self):
        # 指标初始化
        pass
    
    def next(self):
        # 交易逻辑
        pass
```
"""
        
        user_prompt = f"""请生成以下A股量化策略：

【策略名称】{strategy_idea}
【策略类型】{strategy_type}
【额外要求】{context if context else '无'}

请生成完整的Backtrader策略代码。"""
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        print(f"\n🤖 正在生成策略: {strategy_idea}")
        response = self.chat(messages, temperature=0.7, max_tokens=4000)
        
        # 提取代码块
        if "```python" in response:
            code = response.split("```python")[1].split("```")[0].strip()
        elif "```" in response:
            code = response.split("```")[1].split("```")[0].strip()
        else:
            code = response.strip()
        
        return code
    
    def analyze_strategy(self, strategy_code: str, backtest_results: dict) -> str:
        """
        分析策略表现并给出优化建议
        
        Args:
            strategy_code: 策略代码
            backtest_results: 回测结果
        
        Returns:
            str: 分析报告
        """
        messages = [
            {"role": "system", "content": "你是量化策略分析专家，擅长分析策略表现并提供优化建议。"},
            {"role": "user", "content": f"""请分析以下A股量化策略的回测表现：

【策略代码】
{strategy_code[:500]}...

【回测结果】
- 总收益率: {backtest_results.get('total_return', 0):.2%}
- 夏普比率: {backtest_results.get('sharpe_ratio', 0):.2f}
- 最大回撤: {backtest_results.get('max_drawdown', 0):.2%}
- 交易次数: {backtest_results.get('trade_count', 0)}

请提供：
1. 策略表现评价
2. 优化建议
3. 风险提示"""}
        ]
        
        return self.chat(messages, temperature=0.5, max_tokens=1000)


# 全局实例
try:
    llm_client = LLMClient() if config else None
except Exception as e:
    print(f"⚠️ LLM客户端初始化失败: {e}")
    llm_client = None
