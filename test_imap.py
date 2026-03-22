#!/usr/bin/env python3
import imaplib
import os
from dotenv import load_dotenv

load_dotenv()

username = os.getenv('EMAIL_USERNAME', '404error@163.com')
password = os.getenv('EMAIL_IMAP_AUTH', '')

print(f'Connecting to imap.163.com as {username}...')

try:
    mail = imaplib.IMAP4_SSL('imap.163.com', 993)
    print('Connected!')
    
    print('Sending IMAP ID...')
    id_str = f'("name" "email_bank" "version" "1.0.0" "vendor" "email_bank" "contact" "{username}")'
    tag = mail._new_tag()
    mail.send(tag + b' ID ' + id_str.encode() + b'\r\n')
    result = mail._get_tagged_response(tag)
    print(f'ID result: {result}')
    
    print('Logging in...')
    mail.login(username, password)
    print('Login successful!')
    
    mail.select('INBOX')
    
    from datetime import date, timedelta
    start_date = date.today() - timedelta(days=30)
    start_str = start_date.strftime('%d-%b-%Y')
    
    print(f'Searching emails from {start_date}...')
    status, data = mail.search(None, f'(SINCE "{start_str}")')
    
    if status == 'OK':
        email_ids = data[0].split()
        print(f'Found {len(email_ids)} emails')
        
        import email
        from email.header import decode_header
        
        bank_keywords = ['银行', '账单', '信用卡', '账']
        
        for i, num in enumerate(email_ids[:10]):
            status, msg_data = mail.fetch(num, '(RFC822)')
            if status == 'OK':
                for response_part in msg_data:
                    if isinstance(response_part, tuple):
                        msg = email.message_from_bytes(response_part[1])
                        subject_header = msg.get('Subject', '')
                        decoded = decode_header(subject_header)
                        subject = ''
                        for content, charset in decoded:
                            if isinstance(content, bytes):
                                subject += content.decode(charset or 'utf-8', errors='ignore')
                            else:
                                subject += content
                        
                        is_bank = any(kw in subject for kw in bank_keywords)
                        marker = ' [BANK]' if is_bank else ''
                        print(f'  [{i+1}] {subject}{marker}')
    
    mail.logout()
    print('Test passed!')
    
except Exception as e:
    print(f'Error: {e}')
    import traceback
    traceback.print_exc()
