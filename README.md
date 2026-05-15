# 智能房屋租赁系统

基于 **Python + Flask + SQLAlchemy + SQLite** 的全功能房屋租赁管理平台，覆盖租客、房东、管理员三类角色的完整业务流。

---

## 功能概览

### 用户体系
- 三角色权限控制：管理员 / 房东 / 租客
- 密码哈希加密存储，注册邮箱验证码
- 个人资料编辑、收藏房源、浏览历史

### 房源管理
- 18 套杭州各区演示房源，覆盖萧山、西湖、上城、滨江、余杭、拱墅、钱塘、临平、富阳
- 租金区间 ¥2,000 ~ ¥9,000，户型覆盖 1室1厅 ~ 4室2厅
- 发布 / 编辑 / 下架 / 审核流程，每套房源独立图片

### 智能搜索与推荐
- 按区域、商圈、小区、户型、租金范围多维度筛选
- 基于用户行为（收藏、浏览、消息）的推荐排序
- 杭州地图可视化展示房源位置

### AI 智能助手
- 侧边栏对话面板，支持快捷建议（找房推荐 / 合同答疑 / 预约看房 / 报修处理）
- 意图识别：维修 > 合同 > 预约 > 房源问答 > 找房，优先级匹配避免误判
- 多轮对话记忆（会话级别，最多保留 10 轮）
- 找房意图自动返回结构化房源卡片，非找房意图不展示房源
- 数据脱敏处理

### 租赁履约
- 预约看房 → 房东确认 / 拒绝
- 在线电子合同生成与下载
- 租金账单自动生成，模拟支付（银行卡 / 钱包 / 转账）
- 支付成功后邮件 / 系统通知双向提醒

### 维修与投诉
- 租客提交维修申请 / 投诉，房东 / 管理员处理
- 进度实时通知

### 消息与新闻
- 用户间在线消息
- 房东 / 管理员发布租赁新闻

### 报表统计
- 出租率、租金收入、房源地区分布、支付统计
- 图表可视化 + CSV 导出
- 系统操作日志审计

### 邮件提醒
- 支持 QQ 邮箱 / 163 等 SMTP 配置
- 未配置时写入本地 outbox，流程不受影响

---

## 默认演示账号

| 角色 | 用户名 | 密码 | 说明 |
|------|--------|------|------|
| 管理员 | admin | 123456 | 审核房源、处理投诉、查看报表 |
| 房东 | landlord | 123456 | 房东张，3 套房源（含阳光一居） |
| 房东 | landlord2 | 123456 | 房东李，3 套房源（含西湖雅居） |
| 房东 | landlord3 | 123456 | 房东王，3 套房源 |
| 房东 | landlord4 | 123456 | 房东赵，3 套房源 |
| 房东 | landlord5 | 123456 | 房东陈，3 套房源 |
| 房东 | landlord6 | 123456 | 房东刘，3 套房源 |
| 租客 | tenant | 123456 | 租客王，已签合同，有待付账单 |
| 租客 | tenant2 | 123456 | 租客赵，已签合同，有待付账单 |

---

## 快速启动

### 1. 安装依赖

```powershell
cd e:\智能房屋租赁系统
python -m pip install -r requirements.txt
```

### 2. 启动服务

```powershell
python -m waitress --host=0.0.0.0 --port=5000 wsgi:app
```

### 3. 访问

```
http://127.0.0.1:5000
```

首次启动自动创建 SQLite 数据库并填充 18 套演示房源。

---

## 租客支付流程演示

1. 使用 `tenant / 123456` 登录
2. 进入「工作台」→「租金支付」
3. 点击「去支付」→ 模拟支付界面 → 选择支付方式 → 提交
4. 支付成功后状态变为"已支付"

---

## HTTPS 启动

```powershell
python -m flask run --host 127.0.0.1 --port 5443 --cert adhoc
```

浏览器提示自签名证书风险，本地演示可继续访问。

---

## 邮件配置

在系统环境变量或 `.env` 中设置（可选，未配置时写入本地 outbox）：

```powershell
$env:SMTP_HOST="smtp.qq.com"
$env:SMTP_PORT="587"
$env:SMTP_USERNAME="your-email@qq.com"
$env:SMTP_PASSWORD="your-auth-code"
$env:SMTP_FROM="your-email@qq.com"
```

---

## 接入豆包大模型（火山方舟 Ark）

AI 助手默认使用本地关键词规则。设置以下环境变量后，会优先调用豆包获得更智能的回答，调用失败会自动回退本地规则：

```powershell
$env:AI_API_KEY="<你的火山方舟 API Key>"
$env:AI_API_BASE="https://ark.cn-beijing.volces.com/api/v3"
$env:AI_MODEL="doubao-1-5-pro-32k-250115"
```

**获取方式**：

1. 访问 [火山方舟 Ark 控制台](https://www.volcengine.com/product/ark) 并完成认证
2. 在“API Key”页创建并复制 Key
3. 在“在线推理”开通豆包模型（如 `doubao-1-5-pro-32k`）
4. 可选：创建推理接入点（endpoint）后用 `ep-xxxxxxxx` 作为 `AI_MODEL`

设置后重启服务即可生效。

---

## 数据库

默认使用 SQLite（`smart_rental_complete.db`），开箱即用无需额外配置。

如需 MySQL，设置环境变量：

```powershell
$env:DATABASE_URL="mysql+pymysql://root:123456@127.0.0.1:3306/smart_rental?charset=utf8mb4"
```

---

## 项目结构

```
├── app.py              # 主应用（模型/路由/AI/种子数据）
├── wsgi.py             # WSGI 入口
├── requirements.txt    # Python 依赖
├── static/
│   ├── css/style.css   # 全局样式
│   └── js/
│       ├── main.js     # 页面交互
│       ├── ai-assistant.js  # AI 助手前端
│       └── compare.js  # 房源对比
├── templates/          # Jinja2 模板（21 个页面）
├── scripts/            # 辅助脚本
└── tests/              # 单元测试
```

---

## 测试

```powershell
python -m pytest tests/ -q
```
