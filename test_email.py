import sys
import os
from typing import List
import time

sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from email_sender import EmailSender


def extract_emails_from_csv(csv_content: str) -> List[str]:
    """Extract valid email addresses from CSV content."""
    return [email.strip() for email in csv_content.splitlines() if '@' in email]


def send_email_batch(sender: EmailSender, recipients: List[str], batch_number: int, total_batches: int):
    """Send email to a batch of recipients."""
    html_body = """
    <html>
    <head>
        <style>
            body { font-family: Arial, sans-serif; margin: 0; padding: 20px; }
            .header { color: #003366; }
            .content { line-height: 1.5; }
            .signature { color: #555; margin-top: 30px; }
        </style>
    </head>
    <body>
        <div class="content">
            
        </div>
        <div class="signature">
            
        </div>
        <img src=\"cid:logo\" alt=\"Company Logo\" style=\"width: 500px; height: 100px; display: block; margin-top: 20px;\">
    </body>
    </html>
    """

    attachments = [
        os.path.join("src", "")
    ]

    success, result = sender.send_email(
        to_addrs=[recipients[0]],  # Add first recipient to TO field
        subject="",
        body=html_body,
        html=True,
        cc=[],
        bcc=recipients[1:] if len(recipients) > 1 else [],  # Rest go in BCC if there are more than one
        attachments=attachments,
        embedded_images={"": os.path.join("src", "")},
        priority=2
    )

    print(f"\nBatch {batch_number}/{total_batches}:")
    if success:
        print(f"✓ Successfully sent to {len(recipients)} recipients")
    else:
        print(f"✗ Failed to send batch: {result['error']}")

    return success


def send_deliverable_email():
    sender = EmailSender('config/email_config.ini')

    # Combined list of all emails from both files
    emails_list = """
    
"""

    all_emails = extract_emails_from_csv(emails_list)

    # Split into batches of 50
    batch_size = 50
    batches = [all_emails[i:i + batch_size] for i in range(0, len(all_emails), batch_size)]
    total_batches = len(batches)

    print(f"Total recipients: {len(all_emails)}")
    print(f"Number of batches: {total_batches} (max {batch_size} recipients per batch)")

    successful_batches = 0
    for i, batch in enumerate(batches, 1):
        if send_email_batch(sender, batch, i, total_batches):
            successful_batches += 1

        # Wait between batches to avoid rate limiting
        if i < total_batches:
            print("Waiting 60 seconds before sending next batch...")
            time.sleep(60)

    print(f"\nSending complete: {successful_batches}/{total_batches} batches sent successfully")
    print(f"Total recipients processed: {len(all_emails)}")


def send_reply_to_recipient():
    sender = EmailSender('config/email_config.ini')
    recipient = ""
    subject = ""
    html_body = """
    <html>
    <body>
        
    </body>
    </html>
    """
    attachments = [
        os.path.join("src", ""),
        os.path.join("src", "")
    ]
    embedded_images = {"logo": os.path.join("src", "logo.png")}

    # Replace with the actual Message-ID from Brian's email
    original_message_id = ""

    custom_headers = {
        "In-Reply-To": original_message_id,
        "References": original_message_id
    }

    success, result = sender.send_email(
        to_addrs=[recipient],
        subject=subject,
        body=html_body,
        html=True,
        attachments=attachments,
        embedded_images=embedded_images,
        priority=2,
        custom_headers=custom_headers
    )
    print("Success:" if success else "Failed:", result)


if __name__ == "__main__":
    send_deliverable_email()
    # send_reply_to_recipient()