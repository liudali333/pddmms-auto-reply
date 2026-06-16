# pddmms-auto-reply

拼多多商家后台自动 AI 回复系统

基于 AI 大模型的拼多多客服自动回复工具，支持 Cookie 直连，无需复杂依赖。

## 功能特性

- 🤖 **AI 自动回复**：支持通义千问等多种 LLM API，智能生成客服回复
- 🍊 **Cookie 直连**：从浏览器导出 Cookie 即可使用，无需扫码登录
- 🔧 **轻量部署**：SQLite 本地存储，无需 MySQL
- 🚀 **REST API**：提供 HTTP 接口，支持外部系统集成

## 快速部署

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env，填入必要的配置
```

### 3. 启动服务

```bash
python api.py
```

服务启动后访问 `http://127.0.0.1:8000/docs` 查看 API 文档。

## API 接口一览

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/reply` | POST | 推送消息获取 AI 回复 |
| `/api/v1/pdd/cookie` | POST | 保存拼多多 Cookie |
| `/api/v1/pdd/fetch_and_reply` | POST | 拉取消息并自动回复 |
| `/api/v1/admin/config` | GET/PUT | AI 配置管理 |
| `/api/v1/admin/login` | POST | 管理员登录 |

## 项目结构

```
ai-reply-lite/
├── api.py                  # HTTP 入口
├── requirements.txt        # 依赖清单
├── .env.example            # 环境变量示例
├── common/                 # 公共模块（配置、数据库、工具）
│   ├── core/              # 配置加载
│   ├── db/                # 数据库连接
│   ├── models/            # 数据模型
│   ├── services/          # 业务服务
│   └── utils/             # 工具函数
├── agent/                  # AI 回复核心
│   ├── agent_config.py    # 配置构建
│   ├── ai_reply_engine.py # 回复生成
│   ├── llm_client.py      # LLM 调用
│   ├── tools.py           # 工具集
│   └── goods_card_fallback.py  # 商品卡片兜底
├── engine/                 # 消息引擎
│   ├── reply_engine.py   # 回复决策
│   ├── message_consumer.py # 消息消费
│   ├── keyword_matcher.py # 关键词匹配
│   ├── message_filter.py  # 消息过滤
│   ├── business_hours.py  # 营业时间
│   └── risk_control.py   # 风控
└── pdd_client/            # 拼多多渠道接入
    ├── core/             # 基础请求层
    └── api/              # API 封装（发消息、拉会话）
```

## 使用流程

1. **保存 Cookie**：从浏览器导出拼多多 Cookie，调用 `/api/v1/pdd/cookie` 保存
2. **配置 AI**：调用 `/api/v1/admin/config` 配置 LLM API
3. **自动回复**：调用 `/api/v1/pdd/fetch_and_reply` 拉取并回复消息

## License

MIT