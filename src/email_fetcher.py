import imaplib
import email
import re
import os
from email.header import decode_header
from datetime import datetime, date, timedelta
from typing import List, Tuple, Set, Optional, Union


INCOME_DIR = "income"


def get_date_range(
    start_date: Optional[Union[datetime, date]] = None,
    end_date: Optional[Union[datetime, date]] = None,
    force: bool = False
) -> Tuple[date, date]:
    end_date_obj: date
    if end_date is None:
        end_date_obj = date.today()
    elif isinstance(end_date, datetime):
        end_date_obj = end_date.date()
    else:
        end_date_obj = end_date
    
    start_date_obj: date
    if force:
        start_date_obj = end_date_obj - timedelta(days=365*3)
    elif start_date is None:
        start_date_obj = end_date_obj - timedelta(days=365)
    elif isinstance(start_date, datetime):
        start_date_obj = start_date.date()
    else:
        start_date_obj = start_date
    
    return start_date_obj, end_date_obj


def get_bank_name_from_subject(subject: str) -> str:
    bank_mapping = {
        "招商银行": ["招商银行", "招商"],
        "工商银行": ["工商银行", "工行"],
        "建设银行": ["建设银行", "建行"],
        "农业银行": ["农业银行", "农行"],
        "中国银行": ["中国银行", "中行"],
        "交通银行": ["交通银行", "交行"],
        "浦发银行": ["浦发银行", "浦发"],
        "民生银行": ["民生银行", "民生"],
        "兴业银行": ["兴业银行", "兴业"],
        "光大银行": ["光大银行", "光大"],
        "平安银行": ["平安银行", "平安"],
        "中信银行": ["中信银行", "中信"],
        "华夏银行": ["华夏银行", "华夏"],
        "广发银行": ["广发银行", "广发"],
        "邮储银行": ["邮储银行", "邮储"],
    }
    
    for bank_name, keywords in bank_mapping.items():
        for keyword in keywords:
            if keyword in subject:
                return bank_name
    return ""


def connect_imap():
    username = os.getenv("EMAIL_USERNAME", "404error@163.com")
    password = os.getenv("EMAIL_IMAP_AUTH", "")
    
    if not password:
        raise ValueError("EMAIL_IMAP_AUTH not set in .env")
    
    mail = imaplib.IMAP4_SSL("imap.163.com", 993)
    
    id_str = f'("name" "email_bank" "version" "1.0.0" "vendor" "email_bank" "contact" "{username}")'
    tag = mail._new_tag()
    mail.send(tag + b' ID ' + id_str.encode() + b'\r\n')
    mail._get_tagged_response(tag)
    
    mail.login(username, password)
    
    return mail


def decode_mime_header(header):
    if not header:
        return ""
    decoded = decode_header(header)
    result = []
    for content, charset in decoded:
        if isinstance(content, bytes):
            try:
                result.append(content.decode(charset or "utf-8", errors="ignore"))
            except (LookupError, UnicodeDecodeError):
                result.append(content.decode("utf-8", errors="ignore"))
        else:
            result.append(content)
    return "".join(result)


def detect_encoding(data):
    for enc in ['utf-8', 'gbk', 'gb2312', 'gb18030', 'big5']:
        try:
            data.decode(enc)
            return enc
        except:
            continue
    return 'utf-8'


def get_email_body(msg):
    body = ""
    html_body = ""
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            if content_type == "text/plain":
                payload = part.get_payload(decode=True)
                if payload:
                    charset = part.get_content_charset()
                    if not charset or charset == 'unknown-8bit':
                        charset = detect_encoding(payload)
                    try:
                        body += payload.decode(charset, errors="ignore")
                    except (LookupError, UnicodeDecodeError):
                        body += payload.decode("utf-8", errors="ignore")
            elif content_type == "text/html":
                payload = part.get_payload(decode=True)
                if payload:
                    charset = part.get_content_charset()
                    if not charset or charset == 'unknown-8bit':
                        charset = detect_encoding(payload)
                    try:
                        html_body = payload.decode(charset, errors="ignore")
                    except (LookupError, UnicodeDecodeError):
                        html_body = payload.decode("utf-8", errors="ignore")
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset()
            if not charset or charset == 'unknown-8bit':
                charset = detect_encoding(payload)
            content_type = msg.get_content_type()
            try:
                decoded = payload.decode(charset, errors="ignore")
            except (LookupError, UnicodeDecodeError):
                decoded = payload.decode("utf-8", errors="ignore")
            
            if content_type == "text/html":
                html_body = decoded
            else:
                body = decoded
    
    if not body and html_body:
        import re
        body = re.sub(r'<[^>]+>', ' ', html_body)
        body = re.sub(r'\s+', ' ', body).strip()
    
    return body


def get_existing_uids_from_income() -> Set[str]:
    uids = set()
    if not os.path.exists(INCOME_DIR):
        return uids
    
    for bank_name in os.listdir(INCOME_DIR):
        bank_dir = os.path.join(INCOME_DIR, bank_name)
        if not os.path.isdir(bank_dir):
            continue
        for filename in os.listdir(bank_dir):
            if filename.endswith('.txt'):
                uid = filename[:-4]
                uids.add(uid)
    
    return uids


def get_uids_from_imap(start_date: date, end_date: date) -> List[Tuple[str, str]]:
    mail = connect_imap()
    
    try:
        mail.select("INBOX")
        
        start_str = start_date.strftime("%d-%b-%Y")
        end_str = end_date.strftime("%d-%b-%Y")
        
        status, data = mail.search(None, f'(SINCE "{start_str}" BEFORE "{end_str}")')
        
        if status != "OK":
            return []
        
        uid_subject_list = []
        
        for num in data[0].split():
            status, msg_data = mail.fetch(num, "(UID FLAGS)")
            if status != "OK":
                continue
            
            uid = None
            subject = ""
            
            for response_part in msg_data:
                if isinstance(response_part, bytes):
                    uid_match = re.search(r'UID\s+(\d+)', response_part.decode())
                    if uid_match:
                        uid = uid_match.group(1)
                elif isinstance(response_part, tuple):
                    if len(response_part) >= 2 and isinstance(response_part[0], bytes):
                        uid_match = re.search(r'UID\s+(\d+)', response_part[0].decode())
                        if uid_match:
                            uid = uid_match.group(1)
            
            if uid:
                status, header_data = mail.fetch(num, "(BODY[HEADER.FIELDS (SUBJECT)])")
                if status == "OK":
                    for part in header_data:
                        if isinstance(part, tuple) and len(part) >= 2:
                            header_str = part[1].decode(errors="ignore")
                            subject_match = re.search(r'Subject:\s*(.+?)(?:\r\n|\n)', header_str, re.IGNORECASE)
                            if subject_match:
                                subject = decode_mime_header(subject_match.group(1))
                
                uid_subject_list.append((uid, subject))
        
        return uid_subject_list
    finally:
        mail.logout()


def fetch_emails(
    start_date: Optional[Union[datetime, date]] = None,
    end_date: Optional[Union[datetime, date]] = None,
    force: bool = False,
    skip_uids: Optional[Set[str]] = None,
    callback=None
) -> List[Tuple[str, str, str, str]]:
    start_date, end_date = get_date_range(start_date, end_date, force)
    
    if skip_uids is None:
        skip_uids = set()
    
    mail = connect_imap()
    emails = []
    
    try:
        mail.select("INBOX")
        
        start_str = start_date.strftime("%d-%b-%Y")
        end_str = end_date.strftime("%d-%b-%Y")
        
        status, data = mail.search(None, f'(SINCE "{start_str}" BEFORE "{end_str}")')
        
        if status != "OK":
            return emails
        
        for i, num in enumerate(data[0].split()):
            try:
                status, msg_data = mail.fetch(num, "(RFC822 UID)")
                if status != "OK":
                    continue
            except (imaplib.IMAP4.abort, imaplib.IMAP4.error, ConnectionError):
                break
            
            uid = None
            raw_email = None
            
            for response_part in msg_data:
                if isinstance(response_part, tuple):
                    if len(response_part) >= 2:
                        if isinstance(response_part[0], bytes) and b'UID' in response_part[0]:
                            uid_str = response_part[0].decode()
                            uid_match = re.search(r'UID\s+(\d+)', uid_str)
                            if uid_match:
                                uid = uid_match.group(1)
                        if isinstance(response_part[1], bytes):
                            raw_email = response_part[1]
            
            if not uid or uid in skip_uids:
                continue
            
            if not raw_email:
                continue
            
            msg = email.message_from_bytes(raw_email)
            subject = decode_mime_header(msg.get("Subject", ""))
            bank_name = get_bank_name_from_subject(subject)
            
            if bank_name:
                body = get_email_body(msg)
                emails.append((bank_name, subject, body, uid))
                
                if callback:
                    callback(bank_name, subject, body, uid)
    finally:
        mail.logout()
    
    return emails
