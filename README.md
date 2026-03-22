# Email Bank Analysis Tool

自动分析银行账单邮件，提取交易信息并存储到飞书多维表格。

## 工作流程

```
1. 搜索 IMAP 获取 UID 列表（轻量）
2. 对比已有 UID（income/ 或飞书表格）
3. 只拉取缺失的邮件，逐封保存
4. (可选) 用 AI 分析 income/ 里的邮件
5. (可选) 生成 TSV/MD 并写入飞书
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 到 `.env` 并填写。

## 使用方式

### 首次拉取（36个月）

```bash
python main.py --force
```

自动跳过已有 UID，只拉取缺失的。

### 日常拉取（12个月）

```bash
python main.py
```

### 用 AI API 分析

```bash
python main.py --use-ai --clear-feishu
```

读取 `income/`，调用 AI API 分析，生成 TSV/MD，写入飞书。

### 远程模式（Actions）

```bash
python main.py --use-ai
```

用飞书表格对比 UID（而非 income/）。

## 参数说明

| 参数 | 说明 |
|------|------|
| `--force` | 拉取 36 个月（默认 12 个月） |
| `--use-ai` | 用飞书对比 UID + AI 分析 |
| `--start-date` | 起始日期 (YYYY-MM-DD) |
| `--end-date` | 截止日期 (YYYY-MM-DD) |
| `--no-feishu` | 跳过飞书写入 |
| `--clear-feishu` | 写入前清空飞书表格 |

## UID 同步机制

- **本地模式**（无 `--use-ai`）：对比 `income/` 文件夹
- **远程模式**（`--use-ai`）：对比飞书 UID 表（TABLE_*_2）

两种模式都会保存邮件到 `income/`，确保数据一致。

## 输出结构

```
income/
├── 招商银行/
│   ├── 1320992130.txt
│   └── ...
└── 工商银行/
    └── ...

export/
├── 招商银行/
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

## GitHub Actions

每月1号自动执行。需配置 Secrets：

- `EMAIL_IMAP_AUTH`
- `FEISHUAPPID` / `FEISHUSECRET`
- `TABLE_TOKEN` / `TABLE_ID` / `TABLE_VIEW`
- `TABLE_TOKEN_2` / `TABLE_ID_2` / `TABLE_VIEW_2`
- `AI_BASE_URL` / `AI_MODEL` / `AI_KEY`
