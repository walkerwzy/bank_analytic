# Email Bank Analysis Tool

自动分析银行账单邮件，提取交易信息并存储到飞书多维表格。

## 功能特性

- 自动拉取163邮箱中的银行账单邮件
- 使用AI分析邮件内容，提取交易信息
- 生成银行文件夹，包含TSV和MD格式的数据
- 自动写入飞书多维表格
- 支持GitHub Actions定期执行

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 到 `.env` 并填写：

```env
FEISHUAPPID=cli_xxxxxxxxxxxx
FEISHUSECRET=xxxxxxxxxxxxxxxxxxxxxxxx
EMAIL_IMAP_AUTH=xxxxxxxxxxxxxxxx
TABLE_TOKEN=xxxxxxxxxxxxxxxx
TABLE_ID=tblxxxxxxxx
TABLE_VIEW=vewxxxxxxxx
AI_BASE_URL=https://api.openai.com
AI_MODEL=gpt-4
AI_KEY=sk-xxxxxxxxxxxxxxxx
```

### 3. 运行分析

```bash
# 默认拉取最近12个月
python main.py

# 强制拉取36个月
python main.py --force

# 指定日期范围
python main.py --start-date 2024-01-01 --end-date 2024-12-31

# 跳过飞书写入
python main.py --no-feishu

# 清空飞书表格后写入
python main.py --clear-feishu
```

## 输出结构

```
export/
├── 招商银行/
│   ├── details.tsv      # 交易明细
│   └── summary.md       # 卡片概览和年费分析
├── 工商银行/
│   ├── details.tsv
│   └── summary.md
└── ...
```

## 字段说明

| 字段 | 说明 |
|------|------|
| 银行 | 银行名称 |
| 交易日 | 交易发生的日期 |
| 入账日 | 交易入账的日期 |
| 交易内容 | 交易描述/摘要 |
| 金额 | 交易金额（正数） |
| 卡片尾号 | 信用卡后4位 |
| 标签 | AI分类标签 |

## 标签类别

网购、生活缴费、加油、餐饮、交通、娱乐、购物、医疗、教育、旅游、年费、利息、其他

## GitHub Actions

项目配置了GitHub Actions，每月1号自动执行。需要在仓库设置中配置以下Secrets：

- `EMAIL_IMAP_AUTH`
- `FEISHUAPPID`
- `FEISHUSECRET`
- `TABLE_TOKEN`
- `TABLE_ID`
- `TABLE_VIEW`
- `AI_BASE_URL`
- `AI_MODEL`
- `AI_KEY`
