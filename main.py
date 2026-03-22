#!/usr/bin/env python3
import os
import argparse
from datetime import datetime
from dotenv import load_dotenv

from src.email_fetcher import fetch_emails, mark_emails_as_read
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
    
    if not emails:
        print("No emails found. Exiting.")
        return
    
    print("Analyzing emails with AI...")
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
        if args.clear_feishu:
            print("Clearing Feishu table...")
            clear_feishu_table()
        
        print("Writing to Feishu...")
        success = write_to_feishu(all_transactions)
        if success:
            print(f"Successfully wrote {len(all_transactions)} records to Feishu")
        else:
            print("Failed to write to Feishu")
    
    print("Marking emails as read...")
    marked = mark_emails_as_read(
        start_date=start_date,
        end_date=end_date,
        force=args.force
    )
    print(f"Marked {marked} emails as read")
    
    print("Done!")


if __name__ == "__main__":
    main()
