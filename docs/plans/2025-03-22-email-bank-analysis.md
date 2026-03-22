# Email Bank Analysis Tool Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a Python tool that fetches credit card bill emails, uses AI to analyze and structure transaction data, stores results in Feishu Bitable, and runs monthly via GitHub Actions.

**Architecture:** Modular Python application with separate components for email fetching (IMAP), AI analysis (OpenAI-compatible API), data processing (TSV/MD generation), and Feishu integration (SDK for Bitable). Configuration via .env file. GitHub Actions for monthly automation.

**Tech Stack:** Python 3.9+, imap_tools (IMAP library), lark-oapi (Feishu SDK), openai (AI analysis), python-dotenv, GitHub Actions

**Key Technical Notes:**
- **163.com IMAP ID Extension:** 163.com requires RFC 2971 IMAP ID extension. `imap_tools` handles this automatically.
- **Authorization Code:** Must use authorization code (EMAIL_IMAP_AUTH in .env), not login password.
- **Feishu Bitable Limits:** 500 records per batch write operation.
- **Date Filtering:** Use server-side IMAP filtering (`date_gte`, `date_le`) to avoid fetching all emails.

---

## Project Structure

```
email_bank/
├── .env                    # Environment variables (existing)
├── task.md                 # Requirements (existing)
├── requirements.txt        # Python dependencies
├── src/
│   ├── __init__.py
│   ├── email_fetcher.py    # IMAP email fetching
│   ├── ai_analyzer.py      # AI analysis and tagging
│   ├── data_processor.py   # TSV/MD generation
│   └── feishu_writer.py    # Feishu Bitable integration
├── main.py                 # Main entry point
├── export/                 # Output directory
│   └── {bank_name}/        # Bank-specific folders
│       ├── details.tsv     # Transaction records
│       └── summary.md      # Card info and annual fee cycles
└── .github/
    └── workflows/
        └── monthly-bill-analysis.yml
```

---

## Task 1: Project Setup and Configuration

**Files:**
- Create: `requirements.txt`
- Create: `src/__init__.py`
- Create: `.gitignore`
- Create: `main.py` (skeleton)

**Step 1: Create requirements.txt**

```txt
imap-tools==1.7.0
python-dotenv==1.0.0
lark-oapi==1.0.0
openai==1.0.0
```

**Step 2: Create .gitignore**

```gitignore
.env
export/
__pycache__/
*.pyc
```

**Step 3: Create src/__init__.py**

```python
# Email Bank Analysis Tool
```

**Step 4: Create main.py skeleton**

```python
#!/usr/bin/env python3
import os
from dotenv import load_dotenv
from src.email_fetcher import fetch_emails
from src.ai_analyzer import analyze_emails
from src.data_processor import process_data
from src.feishu_writer import write_to_feishu

load_dotenv()

def main():
    pass

if __name__ == "__main__":
    main()
```

**Step 5: Verify setup**

Run: `python main.py`
Expected: No errors (empty output)

---

## Task 2: Email Fetcher Module

**Files:**
- Create: `src/email_fetcher.py`

**Step 1: Write failing test**

Create `tests/test_email_fetcher.py`:

```python
import pytest
from datetime import datetime, timedelta
from src.email_fetcher import get_date_range, fetch_emails

def test_get_date_range_default():
    """Test default 12-month range"""
    start, end = get_date_range()
    assert (end - start).days >= 365

def test_get_date_range_force():
    """Test force=36-month range"""
    start, end = get_date_range(force=True)
    assert (end - start).days >= 1095

def test_get_date_range_custom():
    """Test custom date range"""
    start = datetime(2024, 1, 1)
    end = datetime(2024, 6, 30)
    s, e = get_date_range(start_date=start, end_date=end)
    assert s == start
    assert e == end
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_email_fetcher.py -v`
Expected: FAIL with "No module named 'src.email_fetcher'"

**Step 3: Create email_fetcher.py**

```python
from imap_tools import MailBox, AND, OR
from datetime import datetime, date, timedelta
from typing import List, Tuple, Optional
import os

def get_date_range(
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    force: bool = False
) -> Tuple[date, date]:
    """Calculate date range for email fetching.
    
    Args:
        start_date: Custom start date (optional)
        end_date: Custom end date (optional)
        force: If True, fetch 36 months regardless of other params
    
    Returns:
        Tuple of (start_date, end_date) as date objects
    """
    if end_date is None:
        end_date = date.today()
    elif isinstance(end_date, datetime):
        end_date = end_date.date()
    
    if force:
        # 36 months back
        start_date = end_date - timedelta(days=365*3)
    elif start_date is None:
        # Default 12 months
        start_date = end_date - timedelta(days=365)
    elif isinstance(start_date, datetime):
        start_date = start_date.date()
    
    return start_date, end_date

def get_bank_name_from_subject(subject: str) -> str:
    """Extract bank name from email subject.
    
    Args:
        subject: Email subject line
    
    Returns:
        Bank name or empty string
    """
    bank_keywords = [
        "招商银行", "工商银行", "建设银行", "农业银行", 
        "中国银行", "交通银行", "浦发银行", "民生银行",
        "兴业银行", "光大银行", "平安银行", "中信银行",
        "华夏银行", "广发银行", "邮储银行", "招商", "工行",
        "建行", "农行", "中行", "交行", "浦发", "民生",
        "兴业", "光大", "平安", "中信", "华夏", "广发", "邮储"
    ]
    
    for bank in bank_keywords:
        if bank in subject:
            # Normalize bank names
            if bank in ["招商", "招商银行"]:
                return "招商银行"
            elif bank in ["工行", "工商银行"]:
                return "工商银行"
            elif bank in ["建行", "建设银行"]:
                return "建设银行"
            elif bank in ["农行", "农业银行"]:
                return "农业银行"
            elif bank in ["中行", "中国银行"]:
                return "中国银行"
            elif bank in ["交行", "交通银行"]:
                return "交通银行"
            else:
                return bank
    return ""

def fetch_emails(
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    force: bool = False
) -> List[Tuple[str, str, str]]:
    """Fetch bank-related emails within date range.
    
    Uses imap_tools for cleaner IMAP handling with built-in 163.com support.
    
    Args:
        start_date: Start date for fetching
        end_date: End date for fetching
        force: If True, fetch 36 months
    
    Returns:
        List of (bank_name, subject, body) tuples
    """
    start_date, end_date = get_date_range(start_date, end_date, force)
    
    username = "404error@163.com"
    password = os.getenv("EMAIL_IMAP_AUTH")
    
    if not password:
        raise ValueError("EMAIL_IMAP_AUTH not set in .env")
    
    emails = []
    
    # Connect to 163.com IMAP
    with MailBox("imap.163.com").login(username, password) as mailbox:
        # Search for emails in date range
        # imap_tools handles date filtering server-side
        for msg in mailbox.fetch(
            AND(date_gte=start_date, date_le=end_date),
            mark_seen=False  # Don't mark as read yet
        ):
            # Check if this is a bank email
            bank_name = get_bank_name_from_subject(msg.subject)
            
            if bank_name:
                # Get email body
                body = msg.text or msg.html or ""
                
                # Also check attachments for PDF bills
                attachment_info = []
                for att in msg.attachments:
                    if att.filename.endswith('.pdf'):
                        attachment_info.append(f"[PDF Attachment: {att.filename}]")
                
                if attachment_info:
                    body += "\n" + "\n".join(attachment_info)
                
                emails.append((bank_name, msg.subject, body))
    
    return emails

def mark_emails_as_read(start_date: Optional[datetime] = None, 
                        end_date: Optional[datetime] = None,
                        force: bool = False) -> int:
    """Mark fetched emails as read.
    
    Args:
        start_date: Start date for marking
        end_date: End date for marking
        force: If True, use 36 months
    
    Returns:
        Number of emails marked as read
    """
    start_date, end_date = get_date_range(start_date, end_date, force)
    
    username = "404error@163.com"
    password = os.getenv("EMAIL_IMAP_AUTH")
    
    count = 0
    
    with MailBox("imap.163.com").login(username, password) as mailbox:
        for msg in mailbox.fetch(
            AND(date_gte=start_date, date_le=end_date, seen=False),
            mark_seen=True
        ):
            bank_name = get_bank_name_from_subject(msg.subject)
            if bank_name:
                count += 1
    
    return count
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_email_fetcher.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/email_fetcher.py tests/test_email_fetcher.py
git commit -m "feat: add email fetcher module with IMAP integration"
```

---

## Task 3: AI Analyzer Module

**Files:**
- Create: `src/ai_analyzer.py`

**Step 1: Write failing test**

Create `tests/test_ai_analyzer.py`:

```python
import pytest
from src.ai_analyzer import analyze_email, extract_transactions

def test_extract_transactions():
    """Test transaction extraction from email"""
    email_content = """
    尊敬的客户：
    您尾号1234的信用卡于2024年3月15日消费人民币150.00元。
    交易商户：美团
    """
    transactions = extract_transactions(email_content)
    assert len(transactions) == 1
    assert transactions[0]["amount"] == 150.00
    assert transactions[0]["card_last_4"] == "1234"

def test_analyze_email():
    """Test full email analysis"""
    email_content = """
    招商银行信用卡账单
    账单日：2024年3月15日
    本期应还：1,234.56元
    """
    result = analyze_email(email_content, "招商银行")
    assert result is not None
    assert "bank" in result
    assert result["bank"] == "招商银行"
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_ai_analyzer.py -v`
Expected: FAIL with "No module named 'src.ai_analyzer'"

**Step 3: Create ai_analyzer.py**

```python
import os
import json
from typing import List, Dict, Optional
from openai import OpenAI

# Transaction tags for categorization
TRANSACTION_TAGS = [
    "网购", "生活缴费", "加油", "餐饮", "交通", 
    "娱乐", "购物", "医疗", "教育", "旅游",
    "年费", "利息", "其他"
]

def get_ai_client() -> OpenAI:
    """Get OpenAI-compatible client."""
    return OpenAI(
        base_url=os.getenv("AI_BASE_URL"),
        api_key=os.getenv("AI_KEY")
    )

def analyze_email(email_content: str, bank_name: str) -> Dict:
    """Analyze email content using AI.
    
    Args:
        email_content: Raw email text
        bank_name: Bank name for context
    
    Returns:
        Dict with analysis results including transactions
    """
    client = get_ai_client()
    
    prompt = f"""分析以下银行邮件，提取信用卡交易信息。

银行名称：{bank_name}

邮件内容：
{email_content}

请提取以下信息（JSON格式）：
{{
    "is_bill": true/false,  // 是否为账单邮件
    "is_annual_fee": true/false,  // 是否包含年费
    "transactions": [
        {{
            "transaction_date": "YYYY-MM-DD",  // 交易日
            "posting_date": "YYYY-MM-DD",  // 入账日
            "description": "交易内容/摘要",  // 交易内容
            "amount": 123.45,  // 金额（正数）
            "card_last_4": "1234",  // 卡片尾号
            "tag": "网购"  // 标签：{', '.join(TRANSACTION_TAGS)}
        }}
    ],
    "billing_cycle_start": "YYYY-MM-DD",  // 账单周期开始
    "billing_cycle_end": "YYYY-MM-DD",  // 账单周期结束
    "credit_limit": 50000,  // 信用额度
    "min_payment": 100.00,  // 最低还款额
    "total_due": 1234.56  // 本期应还
}}

注意：
1. 只提取金额为正的交易（负数为还款或退款）
2. 年费交易也要记录
3. 如果无法确定入账日，使用交易日
4. 卡片尾号通常是4位数字"""

    response = client.chat.completions.create(
        model=os.getenv("AI_MODEL"),
        messages=[
            {"role": "system", "content": "你是一个专业的银行账单分析助手。请仔细分析邮件内容，准确提取交易信息。"},
            {"role": "user", "content": prompt}
        ],
        temperature=0.1
    )
    
    result = response.choices[0].message.content
    
    # Parse JSON from response
    try:
        # Extract JSON from potential markdown code blocks
        if "```json" in result:
            json_str = result.split("```json")[1].split("```")[0]
        elif "```" in result:
            json_str = result.split("```")[1].split("```")[0]
        else:
            json_str = result
        
        return json.loads(json_str.strip())
    except json.JSONDecodeError:
        return {"is_bill": False, "transactions": []}

def extract_transactions(email_content: str) -> List[Dict]:
    """Extract transactions from email content.
    
    This is a fallback method using regex if AI fails.
    """
    import re
    
    transactions = []
    
    # Pattern for amount
    amount_pattern = r'(\d{1,3}(?:,\d{3})*\.?\d{0,2})元?'
    
    # Pattern for card number (last 4 digits)
    card_pattern = r'尾号(\d{4})'
    
    # Pattern for date
    date_pattern = r'(\d{4})年(\d{1,2})月(\d{1,2})日'
    
    # Find all potential transactions
    lines = email_content.split('\n')
    for line in lines:
        if '消费' in line or '支出' in line or '扣款' in line:
            amounts = re.findall(amount_pattern, line)
            cards = re.findall(card_pattern, line)
            dates = re.findall(date_pattern, line)
            
            if amounts:
                amount_str = amounts[0].replace(',', '')
                try:
                    amount = float(amount_str)
                    if amount > 0:
                        transaction = {
                            "amount": amount,
                            "card_last_4": cards[0] if cards else "",
                            "transaction_date": f"{dates[0][0]}-{dates[0][1].zfill(2)}-{dates[0][2].zfill(2)}" if dates else "",
                            "description": line.strip(),
                            "tag": "其他"
                        }
                        transactions.append(transaction)
                except ValueError:
                    continue
    
    return transactions

def analyze_all_emails(emails: List[Tuple[str, str, str]]) -> List[Dict]:
    """Analyze multiple emails.
    
    Args:
        emails: List of (bank_name, subject, body) tuples
    
    Returns:
        List of analysis results
    """
    results = []
    
    for bank_name, subject, body in emails:
        analysis = analyze_email(body, bank_name)
        analysis["bank"] = bank_name
        analysis["subject"] = subject
        results.append(analysis)
    
    return results
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_ai_analyzer.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/ai_analyzer.py tests/test_ai_analyzer.py
git commit -m "feat: add AI analyzer module with transaction extraction"
```

---

## Task 4: Data Processor Module

**Files:**
- Create: `src/data_processor.py`

**Step 1: Write failing test**

Create `tests/test_data_processor.py`:

```python
import pytest
import os
import tempfile
from src.data_processor import create_bank_folder, write_details_tsv, write_summary_md

def test_create_bank_folder(tmp_path):
    """Test bank folder creation"""
    bank_name = "招商银行"
    folder_path = create_bank_folder(bank_name, str(tmp_path))
    assert os.path.exists(folder_path)
    assert "招商银行" in folder_path

def test_write_details_tsv(tmp_path):
    """Test TSV file writing"""
    transactions = [
        {
            "transaction_date": "2024-03-15",
            "posting_date": "2024-03-16",
            "description": "美团外卖",
            "amount": 25.50,
            "card_last_4": "1234",
            "tag": "餐饮"
        }
    ]
    filepath = write_details_tsv(transactions, str(tmp_path))
    assert os.path.exists(filepath)
    
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
        assert "美团外卖" in content
        assert "25.5" in content

def test_write_summary_md(tmp_path):
    """Test summary markdown writing"""
    summary_data = {
        "bank": "招商银行",
        "cards": [
            {
                "card_last_4": "1234",
                "billing_day": 15,
                "annual_fee_month": 8,
                "credit_limit": 50000
            }
        ]
    }
    filepath = write_summary_md(summary_data, str(tmp_path))
    assert os.path.exists(filepath)
    
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
        assert "招商银行" in content
        assert "1234" in content
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_data_processor.py -v`
Expected: FAIL with "No module named 'src.data_processor'"

**Step 3: Create data_processor.py**

```python
import os
import csv
from typing import List, Dict
from datetime import datetime

def create_bank_folder(bank_name: str, export_dir: str = "export") -> str:
    """Create folder for bank data.
    
    Args:
        bank_name: Name of the bank
        export_dir: Base export directory
    
    Returns:
        Path to created folder
    """
    # Clean bank name for folder
    safe_name = "".join(c for c in bank_name if c.isalnum() or c in (' ', '-', '_')).strip()
    folder_path = os.path.join(export_dir, safe_name)
    os.makedirs(folder_path, exist_ok=True)
    return folder_path

def write_details_tsv(transactions: List[Dict], folder_path: str) -> str:
    """Write transactions to TSV file.
    
    Args:
        transactions: List of transaction dicts
        folder_path: Folder to write to
    
    Returns:
        Path to created TSV file
    """
    filepath = os.path.join(folder_path, "details.tsv")
    
    # Sort by transaction date
    sorted_transactions = sorted(
        transactions,
        key=lambda x: x.get("transaction_date", ""),
        reverse=True
    )
    
    with open(filepath, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f, delimiter='\t')
        
        # Header
        writer.writerow([
            "银行", "交易日", "入账日", "交易内容", 
            "金额", "卡片尾号", "标签"
        ])
        
        # Data rows
        for t in sorted_transactions:
            writer.writerow([
                t.get("bank", ""),
                t.get("transaction_date", ""),
                t.get("posting_date", ""),
                t.get("description", ""),
                t.get("amount", 0),
                t.get("card_last_4", ""),
                t.get("tag", "")
            ])
    
    return filepath

def write_summary_md(summary_data: Dict, folder_path: str) -> str:
    """Write summary to markdown file.
    
    Args:
        summary_data: Dict with bank summary info
        folder_path: Folder to write to
    
    Returns:
        Path to created MD file
    """
    filepath = os.path.join(folder_path, "summary.md")
    
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(f"# {summary_data.get('bank', '未知银行')} 账户概览\n\n")
        f.write(f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        f.write("## 卡片信息\n\n")
        
        for card in summary_data.get("cards", []):
            f.write(f"### 卡号尾号 {card.get('card_last_4', '未知')}\n\n")
            f.write(f"- **账单日**：每月 {card.get('billing_day', '未知')} 日\n")
            f.write(f"- **年费扣除月份**：{card.get('annual_fee_month', '未知')} 月\n")
            f.write(f"- **信用额度**：¥{card.get('credit_limit', 0):,.2f}\n\n")
        
        # Annual fee analysis
        f.write("## 年费周期分析\n\n")
        f.write("根据账单明细分析，年费通常在上述月份扣除。\n")
        f.write("计费周期为年费扣除月的前12个月。\n\n")
        
        # Statistics
        f.write("## 消费统计\n\n")
        stats = summary_data.get("statistics", {})
        f.write(f"- **总消费笔数**：{stats.get('total_count', 0)} 笔\n")
        f.write(f"- **总消费金额**：¥{stats.get('total_amount', 0):,.2f}\n")
        f.write(f"- **平均每月消费**：¥{stats.get('avg_monthly', 0):,.2f}\n")
    
    return filepath

def process_bank_data(
    bank_name: str,
    transactions: List[Dict],
    summary_data: Dict,
    export_dir: str = "export"
) -> Dict[str, str]:
    """Process all data for a bank.
    
    Args:
        bank_name: Name of the bank
        transactions: List of transactions
        summary_data: Summary information
        export_dir: Base export directory
    
    Returns:
        Dict with paths to created files
    """
    folder_path = create_bank_folder(bank_name, export_dir)
    
    # Add bank name to each transaction
    for t in transactions:
        t["bank"] = bank_name
    
    tsv_path = write_details_tsv(transactions, folder_path)
    md_path = write_summary_md(summary_data, folder_path)
    
    return {
        "folder": folder_path,
        "details_tsv": tsv_path,
        "summary_md": md_path
    }
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_data_processor.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/data_processor.py tests/test_data_processor.py
git commit -m "feat: add data processor module for TSV and MD generation"
```

---

## Task 5: Feishu Writer Module

**Files:**
- Create: `src/feishu_writer.py`

**Step 1: Write failing test**

Create `tests/test_feishu_writer.py`:

```python
import pytest
from src.feishu_writer import format_transaction_for_feishu, prepare_records

def test_format_transaction():
    """Test transaction formatting for Feishu"""
    transaction = {
        "bank": "招商银行",
        "transaction_date": "2024-03-15",
        "posting_date": "2024-03-16",
        "description": "美团外卖",
        "amount": 25.50,
        "card_last_4": "1234",
        "tag": "餐饮"
    }
    formatted = format_transaction_for_feishu(transaction)
    assert "招商银行" in str(formatted)

def test_prepare_records():
    """Test batch record preparation"""
    transactions = [
        {"bank": "招行", "amount": 100, "tag": "网购"},
        {"bank": "招行", "amount": 200, "tag": "餐饮"}
    ]
    records = prepare_records(transactions)
    assert len(records) == 2
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_feishu_writer.py -v`
Expected: FAIL with "No module named 'src.feishu_writer'"

**Step 3: Create feishu_writer.py**

```python
import os
from typing import List, Dict
from lark_oapi.api.bitable.v1 import *

def get_feishu_client():
    """Initialize Feishu client."""
    from lark_oapi import Client
    
    app_id = os.getenv("FEISHUAPPID")
    app_secret = os.getenv("FEISHUSECRET")
    
    if not app_id or not app_secret:
        raise ValueError("Feishu credentials not set in .env")
    
    return Client.builder() \
        .app_id(app_id) \
        .app_secret(app_secret) \
        .build()

def format_transaction_for_feishu(transaction: Dict) -> Dict:
    """Format transaction for Feishu Bitable.
    
    Args:
        transaction: Transaction dict
    
    Returns:
        Formatted dict for Feishu API
    """
    return {
        "fields": {
            "银行": transaction.get("bank", ""),
            "交易日": transaction.get("transaction_date", ""),
            "入账日": transaction.get("posting_date", ""),
            "交易内容": transaction.get("description", ""),
            "金额": transaction.get("amount", 0),
            "卡片尾号": transaction.get("card_last_4", ""),
            "标签": transaction.get("tag", "")
        }
    }

def prepare_records(transactions: List[Dict]) -> List[Dict]:
    """Prepare batch of records for Feishu.
    
    Args:
        transactions: List of transaction dicts
    
    Returns:
        List of formatted records
    """
    return [format_transaction_for_feishu(t) for t in transactions]

def write_to_feishu(transactions: List[Dict]) -> bool:
    """Write transactions to Feishu Bitable.
    
    Args:
        transactions: List of transactions to write
    
    Returns:
        True if successful
    """
    client = get_feishu_client()
    
    table_token = os.getenv("TABLE_TOKEN")
    table_id = os.getenv("TABLE_ID")
    
    if not table_token or not table_id:
        raise ValueError("Table credentials not set in .env")
    
    # Prepare records
    records = prepare_records(transactions)
    
    # Batch create records
    request_builder = BatchCreateAppTableRecordRequest.builder() \
        .table_token(table_token) \
        .table_id(table_id)
    
    request_builder.request_body(
        BatchCreateAppTableRecordRequestBody.builder()
            .records(records)
            .build()
    )
    
    response = client.bitable.v1.app_table_record.batch_create(
        request_builder.build()
    )
    
    return response.success()

def clear_feishu_table() -> bool:
    """Clear all records from Feishu table.
    
    Returns:
        True if successful
    """
    client = get_feishu_client()
    
    table_token = os.getenv("TABLE_TOKEN")
    table_id = os.getenv("TABLE_ID")
    
    # List all records
    request_builder = ListAppTableRecordRequest.builder() \
        .table_token(table_token) \
        .table_id(table_id)
    
    response = client.bitable.v1.app_table_record.list(request_builder.build())
    
    if not response.success():
        return False
    
    # Delete all records
    record_ids = [record.record_id for record in response.data.items]
    
    if record_ids:
        delete_builder = BatchDeleteAppTableRecordRequest.builder() \
            .table_token(table_token) \
            .table_id(table_id)
        
        delete_builder.request_body(
            BatchDeleteAppTableRecordRequestBody.builder()
                .records(record_ids)
                .build()
        )
        
        delete_response = client.bitable.v1.app_table_record.batch_delete(
            delete_builder.build()
        )
        
        return delete_response.success()
    
    return True
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_feishu_writer.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/feishu_writer.py tests/test_feishu_writer.py
git commit -m "feat: add Feishu Bitable writer module"
```

---

## Task 6: Main Entry Point Integration

**Files:**
- Modify: `main.py`

**Step 1: Write integration test**

Create `tests/test_integration.py`:

```python
import pytest
from main import main

def test_main_runs():
    """Test that main function exists and is callable"""
    assert callable(main)
```

**Step 2: Update main.py with full implementation**

```python
#!/usr/bin/env python3
import os
import sys
import argparse
from datetime import datetime
from dotenv import load_dotenv

from src.email_fetcher import fetch_emails, get_bank_name_from_email
from src.ai_analyzer import analyze_all_emails
from src.data_processor import process_bank_data
from src.feishu_writer import write_to_feishu, clear_feishu_table

load_dotenv()

def main():
    parser = argparse.ArgumentParser(description="Email Bank Analysis Tool")
    parser.add_argument("--force", action="store_true", 
                       help="Force fetch 36 months of emails")
    parser.add_argument("--start-date", type=str,
                       help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", type=str,
                       help="End date (YYYY-MM-DD)")
    parser.add_argument("--no-feishu", action="store_true",
                       help="Skip Feishu upload")
    parser.add_argument("--clear-feishu", action="store_true",
                       help="Clear Feishu table before upload")
    
    args = parser.parse_args()
    
    # Parse dates if provided
    start_date = None
    end_date = None
    
    if args.start_date:
        start_date = datetime.strptime(args.start_date, "%Y-%m-%d")
    if args.end_date:
        end_date = datetime.strptime(args.end_date, "%Y-%m-%d")
    
    print("Fetching emails...")
    emails = fetch_emails(
        start_date=start_date,
        end_date=end_date,
        force=args.force
    )
    
    print(f"Found {len(emails)} bank-related emails")
    
    # Analyze emails with AI
    print("Analyzing emails with AI...")
    analyses = analyze_all_emails(emails)
    
    # Group by bank
    bank_data = {}
    for analysis in analyses:
        bank = analysis.get("bank", "未知银行")
        if bank not in bank_data:
            bank_data[bank] = {
                "transactions": [],
                "summary": {"bank": bank, "cards": [], "statistics": {}}
            }
        
        # Add transactions
        for t in analysis.get("transactions", []):
            if t.get("amount", 0) > 0:  # Only positive amounts
                bank_data[bank]["transactions"].append(t)
        
        # Update summary
        if analysis.get("credit_limit"):
            card_info = {
                "card_last_4": t.get("card_last_4", ""),
                "billing_day": analysis.get("billing_day"),
                "annual_fee_month": analysis.get("annual_fee_month"),
                "credit_limit": analysis.get("credit_limit")
            }
            bank_data[bank]["summary"]["cards"].append(card_info)
    
    # Process each bank
    all_transactions = []
    for bank_name, data in bank_data.items():
        print(f"Processing {bank_name}...")
        
        # Calculate statistics
        transactions = data["transactions"]
        total_amount = sum(t.get("amount", 0) for t in transactions)
        total_count = len(transactions)
        
        # Estimate annual fee month from transactions
        annual_fee_transactions = [
            t for t in transactions 
            if t.get("tag") == "年费" or "年费" in t.get("description", "")
        ]
        
        if annual_fee_transactions:
            # Use the month of first annual fee transaction
            fee_date = annual_fee_transactions[0].get("transaction_date", "")
            if fee_date:
                fee_month = datetime.strptime(fee_date, "%Y-%m-%d").month
                for card in data["summary"]["cards"]:
                    card["annual_fee_month"] = fee_month
        
        data["summary"]["statistics"] = {
            "total_count": total_count,
            "total_amount": total_amount,
            "avg_monthly": total_amount / 12 if total_count > 0 else 0
        }
        
        # Write to files
        process_bank_data(
            bank_name=bank_name,
            transactions=transactions,
            summary_data=data["summary"]
        )
        
        all_transactions.extend(transactions)
    
    # Write to Feishu
    if not args.no_feishu and all_transactions:
        if args.clear_feishu:
            print("Clearing Feishu table...")
            clear_feishu_table()
        
        print("Writing to Feishu...")
        success = write_to_feishu(all_transactions)
        if success:
            print("Successfully wrote to Feishu")
        else:
            print("Failed to write to Feishu")
    
    print("Done!")

if __name__ == "__main__":
    main()
```

**Step 3: Run test**

Run: `pytest tests/test_integration.py -v`
Expected: PASS

**Step 4: Commit**

```bash
git add main.py tests/test_integration.py
git commit -m "feat: add main entry point with CLI arguments"
```

---

## Task 7: GitHub Actions Workflow

**Files:**
- Create: `.github/workflows/monthly-bill-analysis.yml`

**Step 1: Create workflow file**

```yaml
name: Monthly Bill Analysis

on:
  schedule:
    # Run on the 1st of every month at 2 AM UTC
    - cron: '0 2 1 * *'
  workflow_dispatch:
    inputs:
      force:
        description: 'Force fetch 36 months'
        required: false
        default: 'false'
        type: choice
        options:
          - 'true'
          - 'false'

jobs:
  analyze-bills:
    runs-on: ubuntu-latest
    
    steps:
      - name: Checkout code
        uses: actions/checkout@v4
      
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
          cache: 'pip'
      
      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt
      
      - name: Run bill analysis
        env:
          EMAIL_IMAP_AUTH: ${{ secrets.EMAIL_IMAP_AUTH }}
          FEISHUAPPID: ${{ secrets.FEISHUAPPID }}
          FEISHUSECRET: ${{ secrets.FEISHUSECRET }}
          TABLE_TOKEN: ${{ secrets.TABLE_TOKEN }}
          TABLE_ID: ${{ secrets.TABLE_ID }}
          TABLE_VIEW: ${{ secrets.TABLE_VIEW }}
          AI_BASE_URL: ${{ secrets.AI_BASE_URL }}
          AI_MODEL: ${{ secrets.AI_MODEL }}
          AI_KEY: ${{ secrets.AI_KEY }}
        run: |
          if [ "${{ github.event.inputs.force }}" = "true" ]; then
            python main.py --force
          else
            python main.py
          fi
      
      - name: Upload artifacts
        uses: actions/upload-artifact@v4
        with:
          name: bill-analysis-results
          path: export/
          retention-days: 30
```

**Step 2: Verify workflow syntax**

Run: `act -n` (if act is installed) or manually review YAML
Expected: Valid YAML syntax

**Step 3: Commit**

```bash
git add .github/workflows/monthly-bill-analysis.yml
git commit -m "ci: add monthly bill analysis workflow"
```

---

## Task 8: Documentation and Final Setup

**Files:**
- Create: `README.md`
- Update: `requirements.txt`

**Step 1: Create README.md**

```markdown
# Email Bank Analysis Tool

自动分析银行账单邮件，提取交易信息并存储到飞书多维表格。

## 功能特性

- 📧 自动拉取163邮箱中的银行账单邮件
- 🤖 使用AI分析邮件内容，提取交易信息
- 📊 生成银行文件夹，包含TSV和MD格式的数据
- 📝 自动写入飞书多维表格
- ⏰ 支持GitHub Actions定期执行

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 到 `.env` 并填写：

```env
FEISHUAPPID=your_feishu_app_id
FEISHUSECRET=your_feishu_app_secret
EMAIL_IMAP_AUTH=your_email_password
TABLE_TOKEN=your_table_token
TABLE_ID=your_table_id
TABLE_VIEW=your_view_id
AI_BASE_URL=https://api.openai.com
AI_MODEL=gpt-4
AI_KEY=your_api_key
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

- 网购
- 生活缴费
- 加油
- 餐饮
- 交通
- 娱乐
- 购物
- 医疗
- 教育
- 旅游
- 年费
- 利息
- 其他

## License

MIT
```

**Step 2: Update requirements.txt**

```txt
python-dotenv==1.0.0
lark-oapi==1.0.0
openai==1.0.0
```

**Step 3: Create .env.example**

```env
# Feishu App Credentials
FEISHUAPPID=cli_xxxxxxxxxxxx
FEISHUSECRET=xxxxxxxxxxxxxxxxxxxxxxxx

# Email IMAP Password
EMAIL_IMAP_AUTH=xxxxxxxxxxxxxxxx

# Feishu Bitable Configuration
TABLE_TOKEN=xxxxxxxxxxxxxxxx
TABLE_ID=tblxxxxxxxx
TABLE_VIEW=vewxxxxxxxx

# AI Configuration
AI_BASE_URL=https://api.openai.com
AI_MODEL=gpt-4
AI_KEY=sk-xxxxxxxxxxxxxxxx
```

**Step 4: Commit**

```bash
git add README.md requirements.txt .env.example
git commit -m "docs: add README and configuration examples"
```

---

## Execution Checklist

After completing all tasks:

1. [ ] Run full test suite: `pytest tests/ -v`
2. [ ] Test email fetching: `python main.py --no-feishu`
3. [ ] Test Feishu integration: `python main.py`
4. [ ] Verify GitHub Actions workflow syntax
5. [ ] Push to repository
6. [ ] Configure GitHub Secrets
7. [ ] Test manual workflow trigger

---

## Notes

- IMAP search uses `SINCE` and `BEFORE` conditions to avoid fetching all emails
- AI analysis includes fallback regex extraction if API fails
- Only positive amounts are recorded (negative = refund/payment)
- Annual fee detection uses transaction tags and keywords
- GitHub Actions runs monthly but can be triggered manually with `--force` option
