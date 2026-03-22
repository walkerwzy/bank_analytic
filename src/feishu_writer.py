import os
from typing import List, Dict, Set
import lark_oapi as lark
from lark_oapi.api.bitable.v1 import *


def get_feishu_client():
    app_id = os.getenv("FEISHUAPPID")
    app_secret = os.getenv("FEISHUSECRET")
    
    if not app_id or not app_secret:
        raise ValueError("Feishu credentials not set in .env")
    
    return lark.Client.builder() \
        .app_id(app_id) \
        .app_secret(app_secret) \
        .build()


def get_uids_from_feishu() -> Set[str]:
    client = get_feishu_client()
    
    table_token = os.getenv("TABLE_TOKEN_2")
    table_id = os.getenv("TABLE_ID_2")
    
    if not table_token or not table_id:
        return set()
    
    uids = set()
    
    while True:
        request = ListAppTableRecordRequest.builder() \
            .app_token(table_token) \
            .table_id(table_id) \
            .page_size(500) \
            .build()
        
        response = client.bitable.v1.app_table_record.list(request)
        
        if response.code != 0:
            print(f"Failed to list UIDs: {response.msg}")
            return uids
        
        for record in response.data.items:
            uid = record.fields.get("UID")
            if uid:
                uids.add(str(uid))
        
        if not response.data.has_more:
            break
    
    return uids


def append_uid_to_feishu(uid: str) -> bool:
    client = get_feishu_client()
    
    table_token = os.getenv("TABLE_TOKEN_2")
    table_id = os.getenv("TABLE_ID_2")
    
    if not table_token or not table_id:
        return False
    
    request = BatchCreateAppTableRecordRequest.builder() \
        .app_token(table_token) \
        .table_id(table_id) \
        .request_body(BatchCreateAppTableRecordRequestBody.builder()
            .records([
                AppTableRecord.builder()
                    .fields({"UID": uid})
                    .build()
            ])
            .build()) \
        .build()
    
    response = client.bitable.v1.app_table_record.batch_create(request)
    
    return response.code == 0


def format_transaction_for_feishu(transaction: Dict) -> Dict:
    return {
        "银行": transaction.get("bank", ""),
        "交易日": transaction.get("transaction_date", ""),
        "入账日": transaction.get("posting_date", transaction.get("transaction_date", "")),
        "交易内容": transaction.get("description", ""),
        "金额": transaction.get("amount", 0),
        "卡片尾号": transaction.get("card_last_4", ""),
        "标签": transaction.get("tag", "")
    }


def prepare_records(transactions: List[Dict]) -> List[Dict]:
    return [format_transaction_for_feishu(t) for t in transactions]


def write_to_feishu(transactions: List[Dict]) -> bool:
    client = get_feishu_client()
    
    table_token = os.getenv("TABLE_TOKEN")
    table_id = os.getenv("TABLE_ID")
    
    if not table_token or not table_id:
        raise ValueError("Table credentials not set in .env")
    
    records_data = prepare_records(transactions)
    
    batch_size = 500
    for i in range(0, len(records_data), batch_size):
        batch = records_data[i:i + batch_size]
        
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
        
        if response.code != 0:
            print(f"Failed to create records: {response.msg}")
            return False
    
    return True


def clear_feishu_table() -> bool:
    client = get_feishu_client()
    
    table_token = os.getenv("TABLE_TOKEN")
    table_id = os.getenv("TABLE_ID")
    
    if not table_token or not table_id:
        raise ValueError("Table credentials not set in .env")
    
    all_record_ids = []
    page_token = None
    
    while True:
        builder = ListAppTableRecordRequest.builder() \
            .app_token(table_token) \
            .table_id(table_id) \
            .page_size(500)
        
        request = builder.build()
        response = client.bitable.v1.app_table_record.list(request)
        
        if response.code != 0:
            print(f"Failed to list records: {response.msg}")
            return False
        
        for record in response.data.items:
            all_record_ids.append(record.record_id)
        
        if not response.data.has_more:
            break
        page_token = response.data.page_token
    
    if not all_record_ids:
        return True
    
    delete_batch_size = 500
    for i in range(0, len(all_record_ids), delete_batch_size):
        batch = all_record_ids[i:i + delete_batch_size]
        
        request = BatchDeleteAppTableRecordRequest.builder() \
            .app_token(table_token) \
            .table_id(table_id) \
            .request_body(BatchDeleteAppTableRecordRequestBody.builder()
                .records(batch)
                .build()) \
            .build()
        
        response = client.bitable.v1.app_table_record.batch_delete(request)
        
        if response.code != 0:
            print(f"Failed to delete records: {response.msg}")
            return False
    
    return True
