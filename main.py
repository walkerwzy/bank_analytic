#!/usr/bin/env python3
import os
import argparse
from datetime import datetime
from dotenv import load_dotenv

from src.email_fetcher import fetch_emails, get_existing_uids_from_income
from src.ai_analyzer import analyze_all_emails
from src.data_processor import process_bank_data

load_dotenv()

INCOME_DIR = "income"


def save_email_to_income(bank_name, subject, body, uid):
    bank_dir = os.path.join(INCOME_DIR, bank_name)
    os.makedirs(bank_dir, exist_ok=True)
    
    filename = f"{uid}.txt"
    filepath = os.path.join(bank_dir, filename)
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(f"UID: {uid}\n")
        f.write(f"Subject: {subject}\n")
        f.write(f"Bank: {bank_name}\n")
        f.write(f"{'='*60}\n")
        f.write(body)


def load_emails_from_income():
    emails = []
    if not os.path.exists(INCOME_DIR):
        return emails
    
    for bank_name in os.listdir(INCOME_DIR):
        bank_dir = os.path.join(INCOME_DIR, bank_name)
        if not os.path.isdir(bank_dir):
            continue
        
        for filename in os.listdir(bank_dir):
            if not filename.endswith('.txt'):
                continue
            
            filepath = os.path.join(bank_dir, filename)
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            
            lines = content.split('\n')
            subject = ""
            for line in lines:
                if line.startswith("Subject: "):
                    subject = line[9:]
                    break
            
            separator_idx = content.find('='*60)
            if separator_idx > 0:
                body = content[separator_idx + 61:]
            else:
                body = content
            
            emails.append((bank_name, subject, body))
    
    return emails


def main():
    parser = argparse.ArgumentParser(description="Email Bank Analysis Tool")
    parser.add_argument("--force", action="store_true", 
                       help="Fetch 36 months (default: 12 months)")
    parser.add_argument("--start-date", type=str,
                       help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", type=str,
                       help="End date (YYYY-MM-DD)")
    parser.add_argument("--no-feishu", action="store_true",
                       help="Skip Feishu upload")
    parser.add_argument("--clear-feishu", action="store_true",
                       help="Clear Feishu table before upload")
    parser.add_argument("--use-ai", action="store_true",
                       help="Use AI API for analysis (for CI/CD)")
    
    args = parser.parse_args()
    
    start_date = None
    end_date = None
    
    if args.start_date:
        start_date = datetime.strptime(args.start_date, "%Y-%m-%d")
    if args.end_date:
        end_date = datetime.strptime(args.end_date, "%Y-%m-%d")
    
    append_uid_to_feishu = None
    get_uids_from_feishu = None
    feishu_uids = set()
    
    try:
        from src.feishu_writer import get_uids_from_feishu, append_uid_to_feishu as _append_uid
        append_uid_to_feishu = _append_uid
    except ImportError:
        pass
    
    income_uids = get_existing_uids_from_income()
    
    if get_uids_from_feishu:
        feishu_uids = get_uids_from_feishu()
        missing_in_feishu = income_uids - feishu_uids
        if missing_in_feishu:
            print(f"Syncing {len(missing_in_feishu)} UIDs from income/ to Feishu...")
            for uid in missing_in_feishu:
                if append_uid_to_feishu:
                    append_uid_to_feishu(uid)
    
    if args.use_ai and get_uids_from_feishu:
        existing_uids = feishu_uids
        print(f"Found {len(existing_uids)} existing UIDs in Feishu")
    else:
        existing_uids = income_uids
        print(f"Found {len(existing_uids)} existing UIDs in income/")
    
    saved_count = 0
    
    def on_email_fetched(bank_name, subject, body, uid):
        nonlocal saved_count
        save_email_to_income(bank_name, subject, body, uid)
        if append_uid_to_feishu:
            append_uid_to_feishu(uid)
        saved_count += 1
    
    print("Fetching emails...")
    emails = fetch_emails(
        start_date=start_date,
        end_date=end_date,
        force=args.force,
        skip_uids=existing_uids,
        callback=on_email_fetched
    )
    
    print(f"Fetched {len(emails)} new bank-related emails, saved {saved_count}")
    
    if not args.use_ai:
        print("Done. Emails saved to income/ for manual analysis.")
        return
    
    print(f"Loading emails from {INCOME_DIR}/...")
    emails = load_emails_from_income()
    
    print(f"Analyzing {len(emails)} emails with AI...")
    analyses = analyze_all_emails(emails)
    
    bank_data = {}
    for analysis in analyses:
        bank = analysis.get("bank", "未知银行")
        if bank not in bank_data:
            bank_data[bank] = {
                "transactions": [],
                "summary": {"bank": bank, "cards": [], "statistics": {}}
            }
        
        for t in analysis.get("transactions", []):
            if t.get("amount", 0) > 0:
                bank_data[bank]["transactions"].append(t)
        
        if analysis.get("credit_limit"):
            for t in analysis.get("transactions", []):
                card_info = {
                    "card_last_4": t.get("card_last_4", ""),
                    "billing_day": analysis.get("billing_day"),
                    "annual_fee_month": None,
                    "credit_limit": analysis.get("credit_limit")
                }
                existing_cards = [c.get("card_last_4") for c in bank_data[bank]["summary"]["cards"]]
                if card_info["card_last_4"] not in existing_cards:
                    bank_data[bank]["summary"]["cards"].append(card_info)
    
    all_transactions = []
    for bank_name, data in bank_data.items():
        print(f"Processing {bank_name}...")
        
        transactions = data["transactions"]
        total_amount = sum(t.get("amount", 0) for t in transactions)
        total_count = len(transactions)
        
        annual_fee_transactions = [
            t for t in transactions 
            if t.get("tag") == "年费" or "年费" in t.get("description", "")
        ]
        
        if annual_fee_transactions:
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
        
        process_bank_data(
            bank_name=bank_name,
            transactions=transactions,
            summary_data=data["summary"]
        )
        
        all_transactions.extend(transactions)
    
    if not args.no_feishu and all_transactions:
        from src.feishu_writer import write_to_feishu, clear_feishu_table
        
        if args.clear_feishu:
            print("Clearing Feishu table...")
            clear_feishu_table()
        
        print("Writing to Feishu...")
        success = write_to_feishu(all_transactions)
        if success:
            print(f"Successfully wrote {len(all_transactions)} records to Feishu")
        else:
            print("Failed to write to Feishu")
    
    print("Done!")


if __name__ == "__main__":
    main()
