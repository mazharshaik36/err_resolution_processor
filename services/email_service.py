import json
import os
import smtplib
from email.message import EmailMessage
from config import BREVO_USER
from config import BREVO_SMTP_KEY
from config import NOTIFY_EMAIL
from config import FROM_EMAIL

SMTP_CONFIG = {
    'host': os.getenv('BREVO_SMTP_HOST', 'smtp-relay.brevo.com'),
    'port': int(os.getenv('BREVO_SMTP_PORT', 587)),
    'user': BREVO_USER,
    'password': BREVO_SMTP_KEY,
}


def create_default_transport():
    return SMTP_CONFIG.copy()


class EmailService:
    def __init__(self, transporter=None):
        self.transporter = transporter or create_default_transport()

    def send_resolution(
        self,
        from_addr=None,
        to_addr=None,
        subject='API Error Resolution',
        resolution=None,
        row=None,
    ):
        if resolution is None:
            raise ValueError('resolution is required')

        from_addr = from_addr or FROM_EMAIL
        to_addr = to_addr or NOTIFY_EMAIL

        if not from_addr:
            raise ValueError('from_addr is required')
        if not to_addr:
            raise ValueError('to_addr is required')

        row_details = ''
        if row is not None:
            row_text = row if isinstance(row, str) else json.dumps(row, indent=2)
            row_details = (
                '<p><strong>Error details:</strong><br/>'
                + row_text.replace('\n', '<br/>')
                + '</p>'
            )

        html = (
            '<p>Dear user,</p>'
            f'{row_details}'
            '<p><strong>Resolution:</strong><br/>'
            f'{resolution}</p>'
            '<p>Thanks,<br/>Support Team</p>'
        )

        message = EmailMessage()
        message['Subject'] = subject
        message['From'] = from_addr
        message['To'] = to_addr
        message.set_content(html, subtype='html')

        with smtplib.SMTP(self.transporter['host'], self.transporter['port']) as smtp:
            smtp.starttls()
            if self.transporter.get('user') and self.transporter.get('password'):
                smtp.login(self.transporter['user'], self.transporter['password'])
            smtp.send_message(message)

        return message
