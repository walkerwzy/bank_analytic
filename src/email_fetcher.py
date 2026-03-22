from imap_tools import MailBox, AND, OR
from datetime import datetime, date, timedelta
from typing import List, Tuple, Optional, Union
import os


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


def fetch_emails(
    start_date: Optional[Union[datetime, date]] = None,
    end_date: Optional[Union[datetime, date]] = None,
    force: bool = False
) -> List[Tuple[str, str, str, str]]:
    start_date, end_date = get_date_range(start_date, end_date, force)
    
    username = "404error@163.com"
    password = os.getenv("EMAIL_IMAP_AUTH")
    
    if not password:
        raise ValueError("EMAIL_IMAP_AUTH not set in .env")
    
    emails = []
    
    criteria = AND(date_gte=start_date, date_le=end_date, subject='账')
    
    with MailBox("imap.163.com").login(username, password) as mailbox:
        for msg in mailbox.fetch(criteria, mark_seen=False):
            bank_name = get_bank_name_from_subject(msg.subject)
            
            if bank_name:
                body = msg.text or msg.html or ""
                
                attachment_info = []
                for att in msg.attachments:
                    if att.filename.endswith('.pdf'):
                        attachment_info.append(f"[PDF Attachment: {att.filename}]")
                
                if attachment_info:
                    body += "\n" + "\n".join(attachment_info)
                
                emails.append((bank_name, msg.subject, body, str(msg.uid)))
    
    return emails


def mark_emails_as_read(start_date: Optional[Union[datetime, date]] = None, 
                        end_date: Optional[Union[datetime, date]] = None,
                        force: bool = False) -> int:
    start_date, end_date = get_date_range(start_date, end_date, force)
    
    username = "404error@163.com"
    password = os.getenv("EMAIL_IMAP_AUTH")
    
    if not password:
        raise ValueError("EMAIL_IMAP_AUTH not set in .env")
    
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
