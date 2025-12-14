# 🏭 A股量化智能体 v2.1

[![Version](https://img.shields.io/badge/version-2.1.0--astock-blue.svg)](VERSION)
[![Python](https://img.shields.io/badge/python-3.10+-green.svg)](https://python.org)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**家族专属的A股量化交易智能体 - AI驱动策略生成 + 双层验证机制**

---

## 📖 项目简介

这是一个专为A股市场设计的量化交易智能体系统，使用Claude Sonnet 4.5自动生成交易策略，并通过双层验证机制（影子交易 + APM模拟盘）确保策略的可靠性。

### 核心特性

- ✅ **AI驱动**: 使用Claude Sonnet 4.5通过OpenRouter API生成策略
- ✅ **A股适配**: 完整支持T+1、涨跌停、交易时间等A股规则
- ✅ **APM数据**: 对接国金证券QMT实时行情数据
- ✅ **双层验证**: 影子交易（快速验证）+ APM模拟盘（真实验证）
- ✅ **专业框架**: 基于Backtrader专业回测框架
- ✅ **达尔文选择**: 自动淘汰差策略，晋升好策略

---

## 🚀 快速开始

### 1. 环境准备

```bash
# 安装Python依赖
pip install -r requirements.txt

# 复制环境变量配置文件
copy .env.example .env
```

### 2. 配置环境变量

编辑 `.env` 文件，填入以下配置：

```env
# OpenRouter API密钥（必需）
OPENROUTER_API_KEY=sk-or-v1-xxxxx

# 模型配置
LLM_MODEL=anthropic/claude-sonnet-4-20250514
LLM_TEMPERATURE=0.7
LLM_MAX_TOKENS=4000

# QMT配置
QMT_PATH=D:\国金证券QMT交易端\bin.x64\Lib\site-packages
QMT_ACCOUNT_ID=your_account_id

# 数据库配置
DB_URI=sqlite:///astock_quant.db

# 交易配置
INITIAL_CASH=100000.0
ENABLE_APM_SIMULATION=false
```

### 3. 获取OpenRouter API密钥

1. 访问 [OpenRouter.ai](https://openrouter.ai/)
2. 注册并登录账户
3. 进入 [Keys页面](https://openrouter.ai/keys) 创建API密钥
4. 将密钥填入 `.env` 文件的 `OPENROUTER_API_KEY`

### 4. 初始化系统

```bash
python main.py init
```

### 5. 开始使用

```bash
# 生成策略
python main.py generate 10

# 回测验证
python main.py backtest

# 达尔文选择
python main.py darwin

# 启动影子交易
python main.py shadow --loop 300
```

或使用便捷脚本：
- 双击 `每日流程.bat` - 执行完整流程
- 双击 `启动影子交易.bat` - 启动循环影子交易

---

## 📁 项目结构

```
v2.1-astock/
├── main.py                 # 主程序入口
├── config.py               # 全局配置
├── db_init.py              # 数据库初始化
├── requirements.txt        # 依赖包
├── .env.example            # 环境变量示例
├── 
├── core/                   # 核心模块
│   └── llm_client.py       # LLM客户端（OpenRouter）
├── 
├── data/                   # 数据层
│   └── apm_data_loader.py  # APM数据加载器
├── 
├── trading/                # 交易规则
│   └── astock_rules.py     # A股规则适配器
├── 
├── strategy/               # 策略层
│   ├── factory.py          # 策略工厂
│   └── darwin.py           # 达尔文选择器
├── 
├── backtest/               # 回测层
│   └── backtrader_engine.py # Backtrader引擎
├── 
├── execution/              # 执行层
│   ├── shadow_runner.py    # 影子交易运行器
│   └── apm_simulator.py    # APM模拟盘执行器
├── 
├── 启动影子交易.bat        # 快捷启动脚本
└── 每日流程.bat            # 每日流程脚本
```

---

## 🎯 使用流程

### 完整流程

```mermaid
graph LR
    A[1. 生成策略] --> B[2. 回测验证]
    B --> C[3. 达尔文选择]
    C --> D{策略优秀?}
    D -->|是| E[4. 影子交易验证]
    D -->|否| F[淘汰]
    E --> G{表现稳定?}
    G -->|是| H[5. APM模拟盘验证]
    G -->|否| F
    H --> I{通过验证?}
    I -->|是| J[人工决策实盘]
    I -->|否| F
```

### 1. 策略生成

```bash
# 生成5个策略
python main.py generate 5

# 生成10个策略
python main.py generate 10
```

使用Claude Sonnet 4.5生成符合Backtrader规范的A股量化策略。

### 2. 回测验证

```bash
python main.py backtest
```

对孵化中的策略进行历史数据回测，评估：
- 总收益率
- 夏普比率
- 最大回撤
- 胜率

### 3. 达尔文选择

```bash
python main.py darwin
```

根据回测表现自动淘汰差策略，晋升优秀策略到活跃状态。

### 4. 影子交易（第一层验证）

```bash
# 单次运行
python main.py shadow

# 循环运行（每5分钟）
python main.py shadow --loop 300
```

在真实市场数据上运行策略，但不实际下单：
- ✅ **优势**: 零风险，快速验证策略逻辑
- ✅ **适用**: 策略初步验证，日常监控
- ⚠️ **限制**: 不考虑成交情况、滑点等真实因素

### 5. APM模拟盘（第二层验证）

```bash
# 同步APM模拟盘数据
python main.py apm sync

# 测试APM连接
python main.py apm test
```

对接国金证券QMT模拟盘，进行真实环境验证：
- ✅ **优势**: 真实撮合、真实滑点、真实成交
- ✅ **适用**: 策略精准验证，实盘前最后一道关卡
- ⚠️ **要求**: 需要QMT客户端和账户

---

## 📊 命令详解

### 基础命令

| 命令 | 说明 | 示例 |
|------|------|------|
| `init` | 初始化系统 | `python main.py init` |
| `generate [N]` | 生成N个策略 | `python main.py generate 10` |
| `backtest` | 回测孵化中的策略 | `python main.py backtest` |
| `darwin` | 达尔文选择 | `python main.py darwin` |
| `report` | 查看报告 | `python main.py report` |
| `daily [N]` | 每日全流程 | `python main.py daily 5` |

### 影子交易命令

| 命令 | 说明 | 示例 |
|------|------|------|
| `shadow` | 单次运行 | `python main.py shadow` |
| `shadow --loop [秒]` | 循环运行 | `python main.py shadow --loop 300` |

### APM模拟盘命令

| 命令 | 说明 | 示例 |
|------|------|------|
| `apm sync` | 同步数据 | `python main.py apm sync` |
| `apm test` | 测试连接 | `python main.py apm test` |

---

## ⚙️ 配置说明

### LLM配置

```python
LLM_MODEL=anthropic/claude-sonnet-4-20250514  # Claude Sonnet 4.5
LLM_TEMPERATURE=0.7                           # 温度（创造性）
LLM_MAX_TOKENS=4000                           # 最大输出token
```

### QMT配置

```python
QMT_PATH=D:\国金证券QMT交易端\bin.x64\Lib\site-packages
QMT_ACCOUNT_ID=your_account_id
ENABLE_APM_SIMULATION=false  # 是否启用APM模拟盘
```

### 交易配置

在 `config.py` 中可以调整：
- 股票池
- 初始资金
- 佣金率
- 涨跌停限制
- 回测时间范围
- 达尔文选择阈值

---

## 🔧 技术栈

- **AI**: OpenRouter + Claude Sonnet 4.5
- **回测**: Backtrader 1.9.78
- **数据**: QMT xtquant + APM
- **语言**: Python 3.10+
- **数据库**: SQLite
- **交易规则**: A股特色（T+1、涨跌停、交易时间）

---

## 📈 性能指标

### 策略生成

- **模型**: Claude Sonnet 4.5
- **成功率**: 目标 95%+
- **代码质量**: ⭐⭐⭐⭐⭐
- **平均代码长度**: 2000-4000字符

### 回测验证

- **数据源**: QMT APM实时数据
- **时间范围**: 默认2023-01至2024-12
- **测试标的数**: 每策略5个
- **评估维度**: 收益率、夏普比率、回撤、胜率

---

## 🛡️ 风控机制

### A股交易规则

- ✅ **T+1限制**: 今日买入明日才能卖出
- ✅ **涨跌停**: 普通股10%，ST股5%，创业板/科创板20%
- ✅ **交易时间**: 9:30-11:30, 13:00-15:00
- ✅ **集合竞价**: 9:15-9:25
- ✅ **最小单位**: 100股（1手）

### 佣金设置

- 佣金率: 万三（0.03%）
- 最低佣金: 5元
- 印花税: 千一（0.1%，仅卖出）

---

## 📝 常见问题

### Q1: 如何获取OpenRouter API密钥？

访问 [OpenRouter.ai](https://openrouter.ai/)，注册账户后在Keys页面创建。

### Q2: 为什么需要双层验证？

- **影子交易**: 快速验证策略逻辑，零成本试错
- **APM模拟盘**: 真实环境验证，确保策略在真实交易中可行

### Q3: 是否支持实盘交易？

本系统专注于策略验证。实盘交易需要人工审核决策，确保安全。

### Q4: QMT路径找不到怎么办？

运行根目录下的 `find_xtquant.py` 脚本自动查找QMT路径。

### Q5: 策略生成失败怎么办？

检查：
1. OpenRouter API密钥是否正确
2. 网络连接是否正常
3. API余额是否充足

---

## 🗺️ 路线图

### v2.2 (计划中)
- 策略参数优化
- 多账户管理
- Web Dashboard

### v2.3 (规划中)
- 策略组合优化
- 风险对冲
- 微信/邮件报警

### v3.0 (未来)
- 云端部署
- 分布式回测
- 深度学习策略

---

## 👥 适用场景

- ✅ **家族量化**: 专为家族资产管理设计
- ✅ **策略研究**: 快速验证量化策略想法
- ✅ **学习实践**: 学习量化交易和AI应用
- ⚠️ **非商业用途**: 不建议用于商业拉投资

---

## 📞 获取帮助

```bash
# 查看帮助
python main.py help

# 查看版本
cat VERSION

# 查看报告
python main.py report
```

---

## ⚖️ 免责声明

本系统仅供学习和研究使用。量化交易有风险，投资需谨慎。使用本系统产生的任何损失，开发者不承担责任。

---

## 📄 License

MIT License

---

**Version**: 2.1.0-astock  
**Last Updated**: 2024-12-14  
**Maintained by**: 家族量化团队  
**Status**: ✅ Production Ready
