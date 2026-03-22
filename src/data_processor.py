import os
import csv
from typing import List, Dict
from datetime import datetime


def create_bank_folder(bank_name: str, export_dir: str = "export") -> str:
    safe_name = "".join(c for c in bank_name if c.isalnum() or c in (' ', '-', '_')).strip()
    folder_path = os.path.join(export_dir, safe_name)
    os.makedirs(folder_path, exist_ok=True)
    return folder_path


def write_details_tsv(transactions: List[Dict], folder_path: str, bank_name: str) -> str:
    filepath = os.path.join(folder_path, "details.tsv")
    
    sorted_transactions = sorted(
        transactions,
        key=lambda x: x.get("transaction_date", ""),
        reverse=True
    )
    
    with open(filepath, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f, delimiter='\t')
        
        writer.writerow([
            "银行", "交易日", "入账日", "交易内容", 
            "金额", "卡片尾号", "标签"
        ])
        
        for t in sorted_transactions:
            writer.writerow([
                bank_name,
                t.get("transaction_date", ""),
                t.get("posting_date", t.get("transaction_date", "")),
                t.get("description", ""),
                t.get("amount", 0),
                t.get("card_last_4", ""),
                t.get("tag", "")
            ])
    
    return filepath


def write_summary_md(summary_data: Dict, folder_path: str) -> str:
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
        
        f.write("## 年费周期分析\n\n")
        f.write("根据账单明细分析，年费通常在上述月份扣除。\n")
        f.write("计费周期为年费扣除月的前12个月。\n\n")
        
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
    folder_path = create_bank_folder(bank_name, export_dir)
    
    tsv_path = write_details_tsv(transactions, folder_path, bank_name)
    md_path = write_summary_md(summary_data, folder_path)
    
    return {
        "folder": folder_path,
        "details_tsv": tsv_path,
        "summary_md": md_path
    }
