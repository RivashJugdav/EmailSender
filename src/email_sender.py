import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.image import MIMEImage
from email.mime.application import MIMEApplication
from email.utils import formataddr, make_msgid, formatdate
from email.header import Header
import configparser
import os
import mimetypes
import socket
import time
import logging
from typing import List, Dict, Union, Tuple, Optional
from concurrent.futures import ThreadPoolExecutor
from html2text import html2text


class EmailSender:
    """
    Enhanced email sender combining features from both implementations
    with improved error handling and security features.
    """

    def __init__(self, config_file='email_config.ini', max_workers: int = 3):
        # Set up logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)

        self.config = self.load_config(config_file)
        self.setup_smtp_config()
        self.connection_pool = ThreadPoolExecutor(max_workers=max_workers)

    def load_config(self, config_file: str) -> configparser.ConfigParser:
        """Load and validate configuration file"""
        if not os.path.exists(config_file):
            raise FileNotFoundError(f"Configuration file not found: {config_file}")

        config = configparser.ConfigParser()
        config.read(config_file)
        return config

    def setup_smtp_config(self):
        """Set up SMTP and email configuration with improved defaults"""
        smtp_config = self.config['SMTP']
        mtp_config = self.config['SMTP']
        self.smtp_server = smtp_config['server']  # should be 'smtp.gmail.com'
        self.smtp_port = int(smtp_config['port'])  # should be 587
        self.smtp_username = smtp_config['username']  # your Gmail address
        self.smtp_password = smtp_config['password']
        self.use_tls = smtp_config.getboolean('use_tls', fallback=True)
        self.use_ssl = smtp_config.getboolean('use_ssl', fallback=False)

        email_config = self.config['EMAIL']
        self.display_name = email_config['display_name']
        self.display_email = email_config['display_email']
        #self.envelope_sender = email_config.get('envelope_sender', self.display_email)
        self.envelope_sender = self.smtp_username

        # Enhanced deliverability settings
        self.rate_limit = self.config.getint('DELIVERABILITY', 'rate_limit', fallback=30)
        self.max_recipients = self.config.getint('DELIVERABILITY', 'max_recipients_per_email', fallback=100)
        self.max_attachment_size = self.config.getint('DELIVERABILITY', 'max_attachment_size_mb',
                                                      fallback=25) * 1024 * 1024
        self.retry_attempts = self.config.getint('DELIVERABILITY', 'retry_attempts', fallback=3)
        self.retry_delay = self.config.getint('DELIVERABILITY', 'retry_delay_seconds', fallback=5)

    def verify_email(self, email: str) -> bool:
        """Verify individual email address format and domain"""
        import re
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'

        if not re.match(pattern, email):
            return False

        domain = email.split('@')[1]
        try:
            import dns.resolver
            mx_records = dns.resolver.resolve(domain, 'MX')
            return len(mx_records) > 0
        except (ImportError, dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
            try:
                socket.gethostbyname(f"smtp.{domain}")
                return True
            except socket.gaierror:
                return False

    def filter_recipients(self, recipients: List[str]) -> List[str]:
        """Filter and validate email recipients"""
        valid_recipients = [
            email for email in recipients
            if self.verify_email(email)
        ]

        if len(valid_recipients) != len(recipients):
            self.logger.warning(
                f"Removed {len(recipients) - len(valid_recipients)} invalid email addresses"
            )

        return valid_recipients

    def verify_attachment(self, attachment_path: str) -> bool:
        """Verify attachment safety and size"""
        if not os.path.exists(attachment_path):
            return False

        unsafe_extensions = ['.exe', '.bat', '.cmd', '.msi', '.js', '.vbs', '.ps1']
        file_ext = os.path.splitext(attachment_path)[1].lower()

        if file_ext in unsafe_extensions:
            self.logger.warning(f"Unsafe attachment type: {file_ext}")
            return False

        if os.path.getsize(attachment_path) > self.max_attachment_size:
            self.logger.warning(f"Attachment too large: {attachment_path}")
            return False

        return True

    def create_message(
            self,
            to_addrs: Union[str, List[str]],
            subject: str,
            body: str,
            html: bool = False,
            cc: Optional[Union[str, List[str]]] = None,
            bcc: Optional[Union[str, List[str]]] = None,
            attachments: Optional[List[str]] = None,
            embedded_images: Optional[Dict[str, str]] = None,
            priority: int = 3,
            custom_headers: Optional[Dict[str, str]] = None
    ) -> Tuple[MIMEMultipart, List[str]]:
        """Create email message with all components and security checks"""
        msg = MIMEMultipart('related')
        alternative = MIMEMultipart('alternative')
        msg.attach(alternative)

        # Process from/sender headers
        msg['From'] = formataddr((str(Header(self.display_name, 'utf-8')), self.display_email))
        msg['Sender'] = self.envelope_sender
        msg['Reply-To'] = self.display_email
        msg['Date'] = formatdate(localtime=True)
        msg['Message-ID'] = make_msgid(domain=self.envelope_sender.split('@')[1])

        # Set custom headers if provided
        if custom_headers:
            for header, value in custom_headers.items():
                msg[header] = value

        # Process and validate recipients
        if isinstance(to_addrs, str):
            to_addrs = [to_addrs]
        valid_to = self.filter_recipients(to_addrs)
        msg['To'] = ', '.join(valid_to)

        # Handle CC
        valid_cc = []
        if cc:
            if isinstance(cc, str):
                cc = [cc]
            valid_cc = self.filter_recipients(cc)
            if valid_cc:
                msg['Cc'] = ', '.join(valid_cc)

        # Handle BCC
        valid_bcc = []
        if bcc:
            if isinstance(bcc, str):
                bcc = [bcc]
            valid_bcc = self.filter_recipients(bcc)

        # Set subject and priority
        msg['Subject'] = Header(subject, 'utf-8')
        if 1 <= priority <= 5:
            msg['X-Priority'] = str(priority)
            msg['X-MSMail-Priority'] = 'Normal' if priority == 3 else 'High' if priority < 3 else 'Low'
            msg['Importance'] = 'Normal' if priority == 3 else 'High' if priority < 3 else 'Low'

        # Add deliverability headers
        msg['List-Unsubscribe'] = f'<mailto:{self.display_email}?subject=unsubscribe>'
        msg['Precedence'] = 'bulk'
        msg['Return-Path'] = self.envelope_sender

        # Handle message body and attachments and embedded images and priority
        if html:
            try:
                plain_text = html2text(body)
            except ImportError:
                import re
                plain_text = re.sub(r'<.*?>', '', body)

            alternative.attach(MIMEText(plain_text, 'plain', 'utf-8'))
            alternative.attach(MIMEText(body, 'html', 'utf-8'))
        else:
            alternative.attach(MIMEText(body, 'plain', 'utf-8'))

        # Process attachments
        if attachments:
            for attachment_path in attachments:
                if self.verify_attachment(attachment_path):
                    with open(attachment_path, 'rb') as file:
                        content_type, encoding = mimetypes.guess_type(attachment_path)
                        if content_type is None or encoding is not None:
                            content_type = 'application/octet-stream'
                        maintype, subtype = content_type.split('/', 1)

                        attachment = MIMEApplication(file.read(), _subtype=subtype)
                        filename = os.path.basename(attachment_path)
                        attachment.add_header('Content-Disposition', 'attachment', filename=filename)
                        msg.attach(attachment)

        # Handle embedded images
        if embedded_images and html:
            for img_id, img_path in embedded_images.items():
                if os.path.exists(img_path) and self.verify_attachment(img_path):
                    with open(img_path, 'rb') as img_file:
                        image = MIMEImage(img_file.read())
                        image.add_header('Content-ID', f'<{img_id}>')
                        image.add_header('Content-Disposition', 'inline')
                        msg.attach(image)

        return msg, valid_to + valid_cc + valid_bcc

    def send_batch(
            self,
            msg: MIMEMultipart,
            recipients: List[str],
            batch_size: int
    ) -> Tuple[bool, Dict]:
        """Send emails in batches with retry logic"""
        try:
            if self.use_ssl:
                with smtplib.SMTP_SSL(self.smtp_server, self.smtp_port, timeout=30) as server:
                    server.login(self.smtp_username, self.smtp_password)
                    
                    for i in range(0, len(recipients), batch_size):
                        batch = recipients[i:i + batch_size]

                        for attempt in range(self.retry_attempts):
                            try:
                                server.sendmail(
                                    self.envelope_sender,
                                    batch,
                                    msg.as_string(),
                                    mail_options=['SMTPUTF8']
                                )
                                break
                            except smtplib.SMTPException as e:
                                if attempt == self.retry_attempts - 1:
                                    raise
                                time.sleep(self.retry_delay)

                        if i + batch_size < len(recipients):
                            time.sleep(60)  # Rate limiting pause between batches
            else:
                with smtplib.SMTP(self.smtp_server, self.smtp_port, timeout=30) as server:
                    if self.use_tls:
                        server.starttls()
                    server.login(self.smtp_username, self.smtp_password)

                    for i in range(0, len(recipients), batch_size):
                        batch = recipients[i:i + batch_size]

                        for attempt in range(self.retry_attempts):
                            try:
                                server.sendmail(
                                    self.envelope_sender,
                                    batch,
                                    msg.as_string(),
                                    mail_options=['SMTPUTF8']
                                )
                                break
                            except smtplib.SMTPException as e:
                                if attempt == self.retry_attempts - 1:
                                    raise
                                time.sleep(self.retry_delay)

                        if i + batch_size < len(recipients):
                            time.sleep(60)  # Rate limiting pause between batches

            return True, {'recipients': recipients, 'subject': msg['Subject']}

        except Exception as e:
            self.logger.error(f"Failed to send email batch: {str(e)}")
            return False, {'error': str(e)}

    def send_email(
            self,
            to_addrs: Union[str, List[str]],
            subject: str,
            body: str,
            html: bool = False,
            cc: Optional[Union[str, List[str]]] = None,
            bcc: Optional[Union[str, List[str]]] = None,
            attachments: Optional[List[str]] = None,
            embedded_images: Optional[Dict[str, str]] = None,
            priority: int = 3,
            custom_headers: Optional[Dict[str, str]] = None
    ) -> Tuple[bool, Dict]:
        """Main method to send emails with all options and safety checks"""
        try:
            msg, all_recipients = self.create_message(
                to_addrs, subject, body, html, cc, bcc,
                attachments, embedded_images, priority, custom_headers
            )

            if not all_recipients:
                return False, {'error': 'No valid recipient addresses'}

            if len(all_recipients) > self.max_recipients:
                return False, {
                    'error': f'Too many recipients ({len(all_recipients)}). '
                             f'Maximum allowed is {self.max_recipients}'
                }

            batch_size = min(len(all_recipients), self.rate_limit)
            future = self.connection_pool.submit(
                self.send_batch, msg, all_recipients, batch_size
            )
            return future.result()

        except Exception as e:
            self.logger.error(f"Failed to send email: {str(e)}")
            return False, {'error': str(e)}

    def __del__(self):
        """Cleanup connection pool on deletion"""
        if self.connection_pool:
            self.connection_pool.shutdown(wait=True)


if __name__ == "__main__":
    # Example usage
    sender = EmailSender()
    success, result = sender.send_email(
        to_addrs=["recipient@example.com"],
        subject="Test Email",
        body="<h1>This is a test email</h1><p>With some HTML content</p>",
        html=True,
        attachments=["test.pdf"],
        priority=2
    )
    print("Success:" if success else "Failed:", result)