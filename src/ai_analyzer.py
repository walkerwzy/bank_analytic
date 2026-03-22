import os
import json
from typing import List, Dict, Tuple
from openai import OpenAI


TRANSACTION_TAGS = [
    "网购", "生活缴费", "加油", "餐饮", "交通", 
    "娱乐", "购物", "医疗", "教育", "旅游",
    "年费", "利息", "其他"
]


def get_ai_client() -> OpenAI:
    return OpenAI(
        base_url=os.getenv("AI_BASE_URL"),
        api_key=os.getenv("AI_KEY")
    )


def analyze_email(email_content: str, bank_name: str) -> Dict:
    client = get_ai_client()
    
    prompt = f"""分析以下银行邮件，提取信用卡交易信息。

银行名称：{bank_name}

邮件内容：
{email_content}

请提取以下信息（JSON格式）：
{{
    "is_bill": true/false,
    "is_annual_fee": true/false,
    "transactions": [
        {{
            "transaction_date": "YYYY-MM-DD",
            "posting_date": "YYYY-MM-DD",
            "description": "交易内容/摘要",
            "amount": 123.45,
            "card_last_4": "1234",
            "tag": "网购"
        }}
    ],
    "billing_cycle_start": "YYYY-MM-DD",
    "billing_cycle_end": "YYYY-MM-DD",
    "credit_limit": 50000,
    "min_payment": 100.00,
    "total_due": 1234.56
}}

注意：
1. 只提取金额为正的交易（负数为还款或退款）
2. 年费交易也要记录
3. 如果无法确定入账日，使用交易日
4. 卡片尾号通常是4位数字
5. tag必须是以下之一：{', '.join(TRANSACTION_TAGS)}"""

    model = os.getenv("AI_MODEL", "gpt-4")

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "你是一个专业的银行账单分析助手。请仔细分析邮件内容，准确提取交易信息。只返回JSON，不要其他文字。"},
            {"role": "user", "content": prompt}
        ],
        temperature=0.1
    )
    
    result = response.choices[0].message.content or ""
    
    try:
        if "```json" in result:
            json_str = result.split("```json")[1].split("```")[0]
        elif "```" in result:
            json_str = result.split("```")[1].split("```")[0]
        else:
            json_str = result
        
        return json.loads(json_str.strip())
    except json.JSONDecodeError:
        return {"is_bill": False, "transactions": []}


def extract_transactions_regex(email_content: str) -> List[Dict]:
    import re
    
    transactions = []
    
    amount_pattern = r'(\d{1,3}(?:,\d{3})*\.?\d{0,2})元?'
    card_pattern = r'尾号(\d{4})'
    date_pattern = r'(\d{4})年(\d{1,2})月(\d{1,2})日'
    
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
    results = []
    
    for bank_name, subject, body in emails:
        try:
            analysis = analyze_email(body, bank_name)
            analysis["bank"] = bank_name
            analysis["subject"] = subject
            results.append(analysis)
        except Exception as e:
            results.append({
                "bank": bank_name,
                "subject": subject,
                "is_bill": False,
                "transactions": [],
                "error": str(e)
            })
    
    return results
