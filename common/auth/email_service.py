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

    def send_verification_email(self, email: str, token: str, required_password_set: bool = False) -> Dict[str, Any]:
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
        if required_password_set:
            verification_url += "&required_password_set=true"
        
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