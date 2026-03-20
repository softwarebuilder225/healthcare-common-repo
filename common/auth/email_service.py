import boto3
import logging
import os
import urllib.parse
from botocore.exceptions import ClientError
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional, Dict, Any, List

from common.utils.config_settings import get_settings

logger = logging.getLogger(__name__)


class EmailService:
    def __init__(self):
        """
        Initialize the SES client
        
        Args:
            region_name: AWS region for SES. If None, uses the default region or environment variable.
        """
        settings = get_settings()

        self.frontend_url   = settings.FRONTEND_URL
        self.default_sender = settings.DEFAULT_EMAIL_SENDER
        self.region_name    = settings.ENV_REGION        
        self.ses_client     = boto3.client('ses', region_name=self.region_name)
        
    def send_email(
        self,
        to_addresses: List[str],
        subject: str,
        text_body: str,
        html_body: Optional[str] = None,
        from_address: Optional[str] = None,
        reply_to: Optional[List[str]] = None,
        cc_addresses: Optional[List[str]] = None,
        bcc_addresses: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Send an email via AWS SES
        
        Args:
            to_addresses: List of recipient email addresses
            subject: Email subject
            text_body: Plain text email body
            html_body: HTML formatted email body (optional)
            from_address: Sender email address (defaults to notify@kitsa.ai)
            reply_to: Reply-to email addresses
            cc_addresses: CC recipient email addresses
            bcc_addresses: BCC recipient email addresses
            
        Returns:
            SES response object
        
        Raises:
            ClientError: If there's an error sending the email
        """
        if not to_addresses:
            raise ValueError("Recipient email address is required")
        
        # Use default sender if not specified
        sender = from_address or self.default_sender
        
        # Create message container
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = sender
        msg['To'] = ', '.join(to_addresses)
        
        if cc_addresses:
            msg['CC'] = ', '.join(cc_addresses)
            
        if reply_to:
            msg['Reply-To'] = ', '.join(reply_to)
        
        # Attach parts
        msg.attach(MIMEText(text_body, 'plain'))
        if html_body:
            msg.attach(MIMEText(html_body, 'html'))
        
        try:
            # Create email parameters for SES
            destinations = {
                'ToAddresses': to_addresses
            }
            
            if cc_addresses:
                destinations['CcAddresses'] = cc_addresses
                
            if bcc_addresses:
                destinations['BccAddresses'] = bcc_addresses
            

            # Send the email via SES
            response = self.ses_client.send_raw_email(
                Source=sender,
                Destinations=to_addresses + (cc_addresses or []) + (bcc_addresses or []),
                RawMessage={'Data': msg.as_string()}
            )
            
            logger.info(f"Email sent! Message ID: {response['MessageId']}")
            return response
            
        except ClientError as e:
            logger.error(f"Error sending email: {e}")
            raise

    def send_verification_email(self, email: str, token: str, set_password: bool = False) -> Dict[str, Any]:
        """
        Send a verification email with a verification link
        
        Args:
            email: Recipient email address
            token: Verification token
            required_password_set: Flag to indicate if a password setting is required (default: False)
            
        Returns:
            SES response object
        """
        
        # Log the URL being used
        logger.info(f"Sending verification email with URL: {self.frontend_url}")
        
        # Build verification URL with properly encoded email
        encoded_email = urllib.parse.quote(email)
        encoded_token = urllib.parse.quote(token)
        verification_url = f"{self.frontend_url}/auth/verify-email?email={encoded_email}&token={encoded_token}"
        if set_password:
            verification_url += "&p=1"
        
        subject = "Verify your email address for Kitsa"
        
        text_body = f"""
Hello,

Thank you for registering with Kitsa. Please verify your email address by clicking the link below:

{verification_url}

If you did not create an account, you can safely ignore this email.

Best regards,
The Kitsa Team
        """
        
        html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Verify Your Email</title>
    <style>
        body {{
            font-family: Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 600px;
            margin: 0 auto;
            padding: 20px;
        }}
        .button {{
            display: inline-block;
            padding: 10px 20px;
            background-color: #2c80b1;
            color: white !important;
            text-decoration: none;
            border-radius: 4px;
            margin: 20px 0;
            font-weight: bold;
        }}
        /* Ensure link in button is white */
        a.button, a.button:link, a.button:visited, a.button:hover, a.button:active {{
            color: white !important;
            text-decoration: none;
        }}
        .footer {{
            margin-top: 30px;
            font-size: 12px;
            color: #777;
        }}
    </style>
</head>
<body>
    <h2>Verify Your Email Address</h2>
    <p>Thank you for registering with Kitsa. To complete your registration, please verify your email address:</p>
    
    <!-- Changed from <a href="..." class="button"> to use a more reliable approach for email clients -->
    <table role="presentation" border="0" cellpadding="0" cellspacing="0" style="margin: 20px 0;">
        <tr>
            <td align="center" style="border-radius: 4px;" bgcolor="#2c80b1">
                <a href="{verification_url}" target="_blank" style="display: inline-block; padding: 10px 20px; font-family: Arial, sans-serif; font-size: 16px; color: #ffffff; text-decoration: none; border-radius: 4px;">
                    Verify Email Address
                </a>
            </td>
        </tr>
    </table>
    
    <p>If the button doesn't work, you can copy and paste the following link into your browser:</p>
    <p><a href="{verification_url}">{verification_url}</a></p>
    
    <p>Please note that this link will expire in 24 hours.</p>
    <p>If you did not create an account, you can safely ignore this email.</p>
    
    <p>Best regards,<br>The Kitsa Team</p>

</body>
</html>
        """
        
        return self.send_email(
            to_addresses=[email],
            subject=subject,
            text_body=text_body,
            html_body=html_body
        )
    
    async def send_password_reset_email(self, email: str, name: str, token: str) -> Dict[str, Any]:
        """
        Send a password reset email with a reset link
        
        Args:
            email: Recipient email address
            name: Recipient's name
            token: Reset token
            
        Returns:
            SES response object
        """
        
        # Build reset URL with properly encoded email and token
        encoded_email = urllib.parse.quote(email)
        encoded_token = urllib.parse.quote(token)
        reset_url = f"{self.frontend_url}/auth/reset-password?email={encoded_email}&token={encoded_token}"
        
        subject = "Reset your password for Kitsa"
        
        text_body = f"""
Hello {name},

We received a request to reset your password for Kitsa. Please click the link below to create a new password:

{reset_url}

This link will expire in 24 hours.

If you did not request a password reset, you can safely ignore this email.

Best regards,
The Kitsa Team
        """
        
        html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Reset Your Password</title>
    <style>
        body {{
            font-family: Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 600px;
            margin: 0 auto;
            padding: 20px;
        }}
        .button {{
            display: inline-block;
            padding: 10px 20px;
            background-color: #2c80b1;
            color: white !important;
            text-decoration: none;
            border-radius: 4px;
            margin: 20px 0;
            font-weight: bold;
        }}
        a.button, a.button:link, a.button:visited, a.button:hover, a.button:active {{
            color: white !important;
            text-decoration: none;
        }}
        .footer {{
            margin-top: 30px;
            font-size: 12px;
            color: #777;
        }}
    </style>
</head>
<body>
    <h2>Reset Your Password</h2>
    <p>Hello {name},</p>
    <p>We received a request to reset your password for Kitsa. To create a new password, please click the button below:</p>
    
    <table role="presentation" border="0" cellpadding="0" cellspacing="0" style="margin: 20px 0;">
        <tr>
            <td align="center" style="border-radius: 4px;" bgcolor="#2c80b1">
                <a href="{reset_url}" target="_blank" style="display: inline-block; padding: 10px 20px; font-family: Arial, sans-serif; font-size: 16px; color: #ffffff; text-decoration: none; border-radius: 4px;">
                    Reset Password
                </a>
            </td>
        </tr>
    </table>
    
    <p>If the button doesn't work, you can copy and paste the following link into your browser:</p>
    <p><a href="{reset_url}">{reset_url}</a></p>
    
    <p>Please note that this link will expire in 24 hours.</p>
    <p>If you did not request a password reset, you can safely ignore this email.</p>
    
    <p>Best regards,<br>The Kitsa Team</p>

</body>
</html>
        """
        
        return self.send_email(
            to_addresses=[email],
            subject=subject,
            text_body=text_body,
            html_body=html_body
        )

    def send_claim_site_email(self, email: str, claim_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Send a claim site confirmation email with all claim details
        
        Args:
            email: Recipient email address
            claim_data: Dictionary containing claim site information
            
        Returns:
            SES response object
        """
        
        subject = "Your Kitsa Site Claim Request - Confirmation"
        
        # Extract claim details (only non-empty values)
        name          = claim_data.get('name') or ''
        contact_email = claim_data.get('contact_email') or ''
        contact_phone = claim_data.get('contact_phone') or ''
        role          = claim_data.get('role') or ''
        comment       = claim_data.get('comment') or ''

        greeting_name = name or 'there'

        # Build text detail lines
        _text_details = []
        if name:          _text_details.append(f"• Name: {name}")
        if contact_email: _text_details.append(f"• Contact Email: {contact_email}")
        if contact_phone: _text_details.append(f"• Contact Phone: {contact_phone}")
        if role:          _text_details.append(f"• Role: {role}")
        _details_text = '\n'.join(_text_details)
        _comment_section = f"\nCOMMENT:\n{comment}\n" if comment else ""

        # Build HTML detail rows
        _html_rows = []
        if name:          _html_rows.append(f'<div class="detail-row"><div class="detail-label">Name:</div><div class="detail-value">{name}</div></div>')
        if contact_email: _html_rows.append(f'<div class="detail-row"><div class="detail-label">Contact Email:</div><div class="detail-value">{contact_email}</div></div>')
        if contact_phone: _html_rows.append(f'<div class="detail-row"><div class="detail-label">Contact Phone:</div><div class="detail-value">{contact_phone}</div></div>')
        if role:          _html_rows.append(f'<div class="detail-row"><div class="detail-label">Role:</div><div class="detail-value">{role}</div></div>')
        _html_detail_rows = '\n            '.join(_html_rows)
        _comment_html = (
            f'<div class="comment-box"><h4 style="margin: 0 0 10px 0; color: #856404;">💬 COMMENT</h4>'
            f'<p style="margin: 0;">{comment}</p></div>'
        ) if comment else ''

        # Create brief summary
        summary = f"Kitsa Site Claim Request - requesting access to Site - {name}" if name else "Kitsa Site Claim Request"
        
        text_body = f"""
Dear {greeting_name},

Thank you for submitting your site claim request to Kitsa. We have received your application and it is currently under review.

CLAIM REQUEST SUMMARY:
{summary}

DETAILED INFORMATION:
{_details_text}
{_comment_section}
NEXT STEPS:
Our team will review your request and verify the provided information.

Please allow Kitsa to verify this information and get back to you.

If you have any questions or need to provide additional information, please don't hesitate to contact our support team.

Best regards,
The Kitsa Team
        """
        
        html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Site Claim Request Confirmation</title>
    <style>
        body {{
            font-family: Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 600px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f9f9f9;
        }}
        .container {{
            background-color: white;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        .header {{
            background-color: #2c80b1;
            color: white;
            padding: 20px;
            border-radius: 8px 8px 0 0;
            margin: -30px -30px 30px -30px;
        }}
        .summary-box {{
            background-color: #f8f9fa;
            border-left: 4px solid #2c80b1;
            padding: 15px;
            margin: 20px 0;
            border-radius: 4px;
        }}
        .details-box {{
            background-color: #f8f9fa;
            border: 1px solid #dee2e6;
            border-radius: 4px;
            padding: 20px;
            margin: 20px 0;
        }}
        .detail-row {{
            display: flex;
            margin: 8px 0;
            border-bottom: 1px solid #eee;
            padding-bottom: 8px;
        }}
        .detail-label {{
            font-weight: bold;
            width: 120px;
            color: #2c80b1;
        }}
        .detail-value {{
            flex: 1;
        }}
        .comment-box {{
            background-color: #fff3cd;
            border: 1px solid #ffeaa7;
            border-radius: 4px;
            padding: 15px;
            margin: 20px 0;
        }}
        .next-steps {{
            background-color: #d1ecf1;
            border: 1px solid #bee5eb;
            border-radius: 4px;
            padding: 15px;
            margin: 20px 0;
        }}
        .footer {{
            margin-top: 30px;
            padding-top: 20px;
            border-top: 1px solid #eee;
            font-size: 12px;
            color: #777;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1 style="margin: 0; font-size: 24px;">Site Claim Request Confirmation</h1>
        </div>
        
        <p>Dear <strong>{greeting_name}</strong>,</p>
        
        <p>Thank you for submitting your site claim request to Kitsa. We have received your application and it is currently under review.</p>
        
        <div class="summary-box">
            <h3 style="margin: 0 0 10px 0; color: #2c80b1;">📋 CLAIM REQUEST SUMMARY</h3>
            <p style="margin: 0; font-weight: bold;">{summary}</p>
        </div>
        
        <h3 style="color: #2c80b1;">📄 DETAILED INFORMATION</h3>
        <div class="details-box">
            {_html_detail_rows}
        </div>
        {_comment_html}
        
        <div class="next-steps">
            <h3 style="margin: 0 0 15px 0; color: #0c5460;">⏳ NEXT STEPS</h3>
            <p style="margin: 0 0 10px 0;">Our team will review your request and verify the provided information.</p>
            <p style="margin: 0; font-weight: bold; color: #0c5460;">Please allow Kitsa to verify this information and get back to you.</p>
        </div>
        
        <p>If you have any questions or need to provide additional information, please don't hesitate to contact our support team at support@kitsa.com.</p>
        
        <p>Best regards,<br><strong>The Kitsa Team</strong></p>
        
        <div class="footer">
            <p>This is an automated message. Please do not reply to this email.</p>
        </div>
    </div>
</body>
</html>
        """
        
        return self.send_email(
            to_addresses=[email],
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            bcc_addresses=['sites@kitsa.com']
        )

    def send_claim_site_notification_email(self, claim_data: Dict[str, Any]) -> None:
        """Send internal notification to sites@kitsa.com for a new site claim request."""
        name          = claim_data.get('name') or ''
        site_id       = claim_data.get('site_id') or ''
        contact_email = claim_data.get('contact_email') or ''
        contact_phone = claim_data.get('contact_phone') or ''
        role          = claim_data.get('role') or ''
        comment       = claim_data.get('comment') or ''

        subject = f"[New Site Claim] Site ID {site_id} — {name}"
        lines = ["New site claim request received.\n"]
        if site_id:       lines.append(f"Site ID: {site_id}")
        if name:          lines.append(f"Claimant Name: {name}")
        if contact_email: lines.append(f"Contact Email: {contact_email}")
        if contact_phone: lines.append(f"Contact Phone: {contact_phone}")
        if role:          lines.append(f"Role: {role}")
        if comment:       lines.extend(["", "Comment:", comment])
        text_body = '\n'.join(lines) + '\n'
        try:
            self.send_email(to_addresses=['sites@kitsa.com'], subject=subject, text_body=text_body)
        except Exception as e:
            logger.error(f"Failed to send internal claim site notification: {e}")

    def send_register_site_email(self, email: str, registration_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Send a site registration confirmation email with all registration details
        
        Args:
            email: Recipient email address
            registration_data: Dictionary containing site registration information
            
        Returns:
            SES response object
        """
        
        subject = "Your Kitsa Site Registration Request - Confirmation"
        
        # Extract registration details (only non-empty values)
        contact_name  = registration_data.get('contact_name') or ''
        site_name     = registration_data.get('site_name') or ''
        site_address  = registration_data.get('site_address') or ''
        site_address2 = registration_data.get('site_address2') or ''
        site_city     = registration_data.get('site_city') or ''
        site_state    = registration_data.get('site_state') or ''
        site_zip_code = registration_data.get('site_zip_code') or ''
        site_country  = registration_data.get('site_country') or ''
        contact_email = registration_data.get('contact_email') or ''
        contact_phone = registration_data.get('contact_phone') or ''
        role          = registration_data.get('role') or ''
        comment       = registration_data.get('comment') or ''

        greeting_name = contact_name or 'there'

        # Create full address from available parts
        state_zip = ' '.join(filter(None, [site_state, site_zip_code]))
        address_parts = [p for p in [site_address, site_address2, site_city, state_zip, site_country] if p]
        full_address = ', '.join(address_parts)

        # Build text detail lines
        _site_text = []
        if site_name:    _site_text.append(f"• Site Name: {site_name}")
        if full_address: _site_text.append(f"• Address: {full_address}")
        _site_text_str = '\n'.join(_site_text)

        _contact_text = []
        if contact_name:  _contact_text.append(f"• Contact Name: {contact_name}")
        if contact_email: _contact_text.append(f"• Contact Email: {contact_email}")
        if contact_phone: _contact_text.append(f"• Contact Phone: {contact_phone}")
        if role:          _contact_text.append(f"• Role: {role}")
        _contact_text_str = '\n'.join(_contact_text)
        _comment_section = f"\nCOMMENT:\n{comment}\n" if comment else ""

        # Build HTML detail rows
        _site_html_rows = []
        if site_name:    _site_html_rows.append(f'<div class="detail-row"><div class="detail-label">Site Name:</div><div class="detail-value">{site_name}</div></div>')
        if full_address: _site_html_rows.append(f'<div class="detail-row"><div class="detail-label">Address:</div><div class="detail-value">{full_address}</div></div>')
        _site_html = '\n            '.join(_site_html_rows)

        _contact_html_rows = []
        if contact_name:  _contact_html_rows.append(f'<div class="detail-row"><div class="detail-label">Contact Name:</div><div class="detail-value">{contact_name}</div></div>')
        if contact_email: _contact_html_rows.append(f'<div class="detail-row"><div class="detail-label">Contact Email:</div><div class="detail-value">{contact_email}</div></div>')
        if contact_phone: _contact_html_rows.append(f'<div class="detail-row"><div class="detail-label">Contact Phone:</div><div class="detail-value">{contact_phone}</div></div>')
        if role:          _contact_html_rows.append(f'<div class="detail-row"><div class="detail-label">Role:</div><div class="detail-value">{role}</div></div>')
        _contact_html = '\n            '.join(_contact_html_rows)

        _comment_html = (
            f'<div class="comment-box"><h4 style="margin: 0 0 10px 0; color: #856404;">💬 COMMENT</h4>'
            f'<p style="margin: 0;">{comment}</p></div>'
        ) if comment else ''

        # Create brief summary
        summary = f"Site Registration Request - {site_name} at {full_address}" if site_name else "Site Registration Request"
        
        text_body = f"""
Dear {greeting_name},

Thank you for submitting your site registration request to Kitsa. We have received your application and it is currently under review.

REGISTRATION REQUEST SUMMARY:
{summary}

SITE INFORMATION:
{_site_text_str}

CONTACT INFORMATION:
{_contact_text_str}
{_comment_section}
NEXT STEPS:
Our team will review your registration request and verify the provided information.

If you have any questions or need to provide additional information, please reach out to our support team at support@kitsa.com.

Best regards,
The Kitsa Team
        """
        
        html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>Site Registration Request Confirmation</title>
    <style>
        body {{
            font-family: Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 600px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f9f9f9;
        }}
        .container {{
            background-color: white;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        .header {{
            background-color: #2c80b1;
            color: white;
            padding: 20px;
            border-radius: 8px 8px 0 0;
            margin: -30px -30px 30px -30px;
        }}
        .reference-box {{
            background-color: #e8f4fd;
            border-left: 4px solid #2c80b1;
            padding: 15px;
            margin: 20px 0;
            border-radius: 4px;
            text-align: center;
        }}
        .summary-box {{
            background-color: #f8f9fa;
            border-left: 4px solid #2c80b1;
            padding: 15px;
            margin: 20px 0;
            border-radius: 4px;
        }}
        .details-box {{
            background-color: #f8f9fa;
            border: 1px solid #dee2e6;
            border-radius: 4px;
            padding: 20px;
            margin: 20px 0;
        }}
        .detail-row {{
            display: flex;
            margin: 8px 0;
            border-bottom: 1px solid #eee;
            padding-bottom: 8px;
        }}
        .detail-label {{
            font-weight: bold;
            width: 120px;
            color: #2c80b1;
        }}
        .detail-value {{
            flex: 1;
        }}
        .comment-box {{
            background-color: #fff3cd;
            border: 1px solid #ffeaa7;
            border-radius: 4px;
            padding: 15px;
            margin: 20px 0;
        }}
        .next-steps {{
            background-color: #d1ecf1;
            border: 1px solid #bee5eb;
            border-radius: 4px;
            padding: 15px;
            margin: 20px 0;
        }}
        .footer {{
            margin-top: 30px;
            padding-top: 20px;
            border-top: 1px solid #eee;
            font-size: 12px;
            color: #777;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1 style="margin: 0; font-size: 24px;">Site Registration Request Confirmation</h1>
        </div>
        
        <p>Dear <strong>{greeting_name}</strong>,</p>
        
        <p>Thank you for submitting your site registration request to Kitsa. We have received your application and it is currently under review.</p>
                
        <div class="summary-box">
            <h3 style="margin: 0 0 10px 0; color: #2c80b1;">🏥 REGISTRATION REQUEST SUMMARY</h3>
            <p style="margin: 0; font-weight: bold;">{summary}</p>
        </div>
        
        <h3 style="color: #2c80b1;">🏢 SITE INFORMATION</h3>
        <div class="details-box">
            {_site_html}
        </div>
        
        <h3 style="color: #2c80b1;">👤 CONTACT INFORMATION</h3>
        <div class="details-box">
            {_contact_html}
        </div>
        {_comment_html}
        
        <div class="next-steps">
            <h3 style="margin: 0 0 15px 0; color: #0c5460;">⏳ NEXT STEPS</h3>
            <p style="margin: 0 0 10px 0;">Our team will review your registration request and verify the provided information.</p>
        </div>
        
        <p>If you have any questions or need to provide additional information, please don't hesitate to contact our support team at support@kitsa.com.</p>
        
        <p>Best regards,<br><strong>The Kitsa Team</strong></p>
        
        <div class="footer">
            <p>This is an automated message. Please do not reply to this email.</p>
        </div>
    </div>
</body>
</html>
        """
        
        return self.send_email(
            to_addresses=[email],
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            bcc_addresses=['sites@kitsa.com']
        )

    def send_register_site_notification_email(self, registration_data: Dict[str, Any]) -> None:
        """Send internal notification to sites@kitsa.com for a new site registration request."""
        contact_name  = registration_data.get('contact_name') or ''
        site_name     = registration_data.get('site_name') or ''
        site_address  = registration_data.get('site_address') or ''
        site_city     = registration_data.get('site_city') or ''
        site_state    = registration_data.get('site_state') or ''
        site_zip_code = registration_data.get('site_zip_code') or ''
        site_country  = registration_data.get('site_country') or ''
        contact_email = registration_data.get('contact_email') or ''
        contact_phone = registration_data.get('contact_phone') or ''
        role          = registration_data.get('role') or ''
        comment       = registration_data.get('comment') or ''
        reference     = registration_data.get('reference_number') or ''

        full_address = ', '.join(filter(None, [site_address, site_city, site_state, site_zip_code, site_country]))
        subject = f"[New Site Registration] {site_name} — {reference}"
        lines = ["New site registration request received.\n"]
        if reference:     lines.append(f"Reference: {reference}")
        if site_name:     lines.append(f"Site Name: {site_name}")
        if full_address:  lines.append(f"Address: {full_address}")
        if any([contact_name, contact_email, contact_phone, role]):
            lines.append("")
        if contact_name:  lines.append(f"Contact Name: {contact_name}")
        if contact_email: lines.append(f"Contact Email: {contact_email}")
        if contact_phone: lines.append(f"Contact Phone: {contact_phone}")
        if role:          lines.append(f"Role: {role}")
        if comment:       lines.extend(["", "Comment:", comment])
        text_body = '\n'.join(lines) + '\n'
        try:
            self.send_email(to_addresses=['sites@kitsa.com'], subject=subject, text_body=text_body)
        except Exception as e:
            logger.error(f"Failed to send internal register site notification: {e}")
