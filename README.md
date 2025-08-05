# EmailSender

![Logo](assets/images/cj-logo.png)

## Overview

**EmailSender** is a robust Python tool for sending batch emails with HTML content, attachments, and embedded images. It is designed for reliability, deliverability, and ease of use, making it ideal for professional and personal bulk email needs.

## Features
- Batch email sending with rate limiting
- HTML and plain text support
- Attachments and embedded images
- Email address validation (including MX record check)
- Configurable via INI file
- Logging and error handling
- Reply support with custom headers

## Setup

1. **Clone the repository:**
   ```bash
   git clone https://github.com/yourusername/EmailSender.git
   cd EmailSender
   ```
2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
3. **Configure email settings:**
   - Edit `config/email_config.ini` with your SMTP and email details.

## Usage

### Sending Batch Emails
Edit `test_email.py` to add your recipient emails and run:
```bash
python test_email.py
```

### Replying to a Recipient
Uncomment and configure the `send_reply_to_recipient()` function in `test_email.py`.

## Configuration
See `config/email_config.ini` for SMTP and email settings. Example:
```ini
[SMTP]
server = smtp.gmail.com
port = 587
username = your_email@gmail.com
password = your_password
use_tls = true
use_ssl = false

[EMAIL]
display_name = Your Name
display_email = your_email@gmail.com

[DELIVERABILITY]
rate_limit = 30
max_recipients_per_email = 100
max_attachment_size_mb = 25
retry_attempts = 3
retry_delay_seconds = 5
```

## License
MIT License. See [LICENSE](LICENSE).

## Contact
For questions or contributions, open an issue or contact [your.email@example.com](mailto:your.email@example.com).