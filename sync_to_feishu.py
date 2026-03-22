#!/usr/bin/env python3
"""同步export目录下的TSV数据到飞书多维表格"""
import os
import csv
from datetime import datetime
from dotenv import load_dotenv
from src.feishu_writer import get_feishu_client
from lark_oapi.api.bitable.v1 import *

load_dotenv()

EXPORT_DIR = 'export'

def convert_date(date_str):
    try:
        dt = datetime.strptime(date_str, '%Y/%m/%d')
        return int(dt.timestamp() * 1000)
    except:
        return None

def get_existing_records():
    client = get_feishu_client()
    table_token = os.getenv('TABLE_TOKEN')
    table_id = os.getenv('TABLE_ID')
    
    existing = set()
    
    request = ListAppTableRecordRequest.builder() \
        .app_token(table_token) \
        .table_id(table_id) \
        .page_size(500) \
        .build()
    
    response = client.bitable.v1.app_table_record.list(request)
    
    if response.code == 0:
        for record in response.data.items:
            key = (
                record.fields.get('银行', ''),
                record.fields.get('交易日', 0),
                record.fields.get('金额', 0),
                record.fields.get('卡片尾号', '')
            )
            existing.add(key)
    
    return existing

def sync_to_feishu():
    client = get_feishu_client()
    table_token = os.getenv('TABLE_TOKEN')
    table_id = os.getenv('TABLE_ID')
    
    print('获取飞书已有记录...')
    existing = get_existing_records()
    print(f'已有 {len(existing)} 条记录')
    
    all_transactions = []
    banks = [d for d in os.listdir(EXPORT_DIR) if os.path.isdir(os.path.join(EXPORT_DIR, d))]
    
    for bank in sorted(banks):
        tsv_path = os.path.join(EXPORT_DIR, bank, 'details.tsv')
        if not os.path.exists(tsv_path):
            continue
        
        with open(tsv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f, delimiter='\t')
            for row in reader:
                try:
                    amount = float(row.get('amount', 0))
                except:
                    amount = 0
                
                transaction_date = convert_date(row.get('transaction_date', ''))
                card_last_4 = row.get('card_last_4', '')
                
                key = (row.get('bank', ''), transaction_date, amount, card_last_4)
                if key not in existing:
                    all_transactions.append({
                        '银行': row.get('bank', ''),
                        '交易日': transaction_date,
                        '入账日': convert_date(row.get('posting_date', '')),
                        '交易内容': row.get('description', ''),
                        '金额': amount,
                        '卡片尾号': card_last_4,
                        '标签': row.get('tag', '')
                    })
    
    if not all_transactions:
        print('没有新记录需要同步')
        return
    
    print(f'准备同步 {len(all_transactions)} 条新记录')
    
    batch_size = 500
    success_count = 0
    
    for i in range(0, len(all_transactions), batch_size):
        batch = all_transactions[i:i + batch_size]
        
        request = BatchCreateAppTableRecordRequest.builder() \
            .app_token(table_token) \
            .table_id(table_id) \
            .request_body(BatchCreateAppTableRecordRequestBody.builder()
                .records([
                    AppTableRecord.builder()
                        .fields(record)
                        .build()
                    for record in batch
                ])
                .build()) \
            .build()
        
        response = client.bitable.v1.app_table_record.batch_create(request)
        
        if response.code == 0:
            success_count += len(batch)
            print(f'批次 {i//batch_size + 1}: 成功写入 {len(batch)} 笔')
        else:
            print(f'批次 {i//batch_size + 1}: 失败 - {response.msg}')
            break
    
    print(f'同步完成! 共写入 {success_count} 条新记录')

if __name__ == '__main__':
    sync_to_feishu()
