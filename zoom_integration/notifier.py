"""
Notification Module

Sends action item summaries via email and/or Slack.
Supports multiple notification channels with graceful fallbacks.

Security:
- SMTP credentials from environment
- Slack webhook URL from environment
- No sensitive data in logs

Author: Generated for Gallup AI Governance
"""

import json
import logging
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

import requests

logger = logging.getLogger("notifier")


# =============================================================================
# Configuration
# =============================================================================

class NotifierConfig:
    """Notification configuration from environment."""
    
    # Email settings
    SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
    SMTP_USER = os.environ.get("SMTP_USER")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD")
    EMAIL_FROM = os.environ.get("EMAIL_FROM", "noreply@example.com")
    EMAIL_FROM_NAME = os.environ.get("EMAIL_FROM_NAME", "Meeting Action Extractor")
    
    # Slack settings
    SLACK_WEBHOOK_URL = os.environ.get("SLACK_WEBHOOK_URL")
    SLACK_DEFAULT_CHANNEL = os.environ.get("SLACK_DEFAULT_CHANNEL", "#meeting-actions")
    
    # Feature flags
    EMAIL_ENABLED = os.environ.get("EMAIL_ENABLED", "true").lower() == "true"
    SLACK_ENABLED = os.environ.get("SLACK_ENABLED", "false").lower() == "true"


# =============================================================================
# Email Notifications
# =============================================================================

def send_action_items_email(
    to_email: str,
    meeting_topic: str,
    action_items: list[dict],
    escalated: bool = False,
    cost: float = 0.0,
    cc_emails: Optional[list[str]] = None
) -> bool:
    """
    Send action items summary via email.
    
    Args:
        to_email: Recipient email address
        meeting_topic: Meeting title
        action_items: List of extracted action items
        escalated: Whether Opus was used for this extraction
        cost: Processing cost
        cc_emails: Optional CC recipients
        
    Returns:
        True if email sent successfully
    """
    if not NotifierConfig.EMAIL_ENABLED:
        logger.info("Email notifications disabled")
        return False
    
    if not NotifierConfig.SMTP_USER or not NotifierConfig.SMTP_PASSWORD:
        logger.warning("SMTP credentials not configured")
        return False
    
    try:
        # Build email
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"Action Items: {meeting_topic}"
        msg["From"] = f"{NotifierConfig.EMAIL_FROM_NAME} <{NotifierConfig.EMAIL_FROM}>"
        msg["To"] = to_email
        
        if cc_emails:
            msg["Cc"] = ", ".join(cc_emails)
        
        # Plain text version
        text_body = _build_text_email(meeting_topic, action_items, escalated)
        msg.attach(MIMEText(text_body, "plain"))
        
        # HTML version
        html_body = _build_html_email(meeting_topic, action_items, escalated)
        msg.attach(MIMEText(html_body, "html"))
        
        # Send
        all_recipients = [to_email] + (cc_emails or [])
        
        with smtplib.SMTP(NotifierConfig.SMTP_HOST, NotifierConfig.SMTP_PORT) as server:
            server.starttls()
            server.login(NotifierConfig.SMTP_USER, NotifierConfig.SMTP_PASSWORD)
            server.sendmail(NotifierConfig.EMAIL_FROM, all_recipients, msg.as_string())
        
        logger.info(f"Email sent to {to_email}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to send email: {e}")
        return False


def _build_text_email(topic: str, items: list[dict], escalated: bool) -> str:
    """Build plain text email body."""
    lines = [
        f"Action Items from: {topic}",
        "=" * 50,
        "",
    ]
    
    if escalated:
        lines.append("⚠️  This meeting was flagged for special review due to sensitive content.")
        lines.append("")
    
    if not items:
        lines.append("No action items were identified in this meeting.")
    else:
        lines.append(f"Total: {len(items)} action item(s)")
        lines.append("")
        
        for item in items:
            lines.append(f"[{item['id']}] {item['assignee']}")
            lines.append(f"    Task: {item['task']}")
            lines.append(f"    Due: {item.get('due_date') or 'Not specified'}")
            lines.append(f"    Priority: {item['priority']}")
            
            if item.get('requires_human_review'):
                lines.append("    ⚠️ Requires human review")
            
            lines.append("")
    
    lines.extend([
        "-" * 50,
        "This summary was automatically generated.",
        "Review for accuracy before acting on these items."
    ])
    
    return "\n".join(lines)


def _build_html_email(topic: str, items: list[dict], escalated: bool) -> str:
    """Build HTML email body."""
    
    # Priority colors
    priority_colors = {
        "high": "#e74c3c",
        "medium": "#f39c12",
        "low": "#27ae60"
    }
    
    items_html = ""
    for item in items:
        review_badge = ""
        if item.get('requires_human_review'):
            review_badge = '<span style="background:#e74c3c;color:white;padding:2px 6px;border-radius:3px;font-size:11px;margin-left:8px;">Review Required</span>'
        
        priority_color = priority_colors.get(item['priority'], '#666')
        
        items_html += f"""
        <div style="border:1px solid #e0e0e0;border-radius:8px;padding:16px;margin-bottom:12px;background:#fafafa;">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                <strong style="font-size:15px;">{item['assignee']}</strong>
                <span style="background:{priority_color};color:white;padding:3px 10px;border-radius:12px;font-size:12px;text-transform:uppercase;">{item['priority']}</span>
            </div>
            <p style="margin:8px 0;color:#333;">{item['task']}</p>
            <div style="font-size:13px;color:#666;">
                <span style="margin-right:16px;">📅 {item.get('due_date') or 'No due date'}</span>
                <span style="color:#999;">ID: {item['id']}</span>
                {review_badge}
            </div>
        </div>
        """
    
    escalation_banner = ""
    if escalated:
        escalation_banner = """
        <div style="background:#fff3cd;border:1px solid #ffc107;border-radius:8px;padding:12px 16px;margin-bottom:20px;">
            ⚠️ <strong>Note:</strong> This meeting contained sensitive content and received enhanced review.
        </div>
        """
    
    if not items:
        items_html = """
        <div style="text-align:center;padding:40px;color:#666;">
            <p style="font-size:16px;">No action items were identified in this meeting.</p>
        </div>
        """
    
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
    </head>
    <body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;max-width:600px;margin:0 auto;padding:20px;color:#333;">
        <div style="border-bottom:3px solid #6366f1;padding-bottom:16px;margin-bottom:24px;">
            <h1 style="margin:0;font-size:22px;color:#1f2937;">Action Items</h1>
            <p style="margin:8px 0 0;color:#666;font-size:14px;">{topic}</p>
        </div>
        
        {escalation_banner}
        
        <div style="margin-bottom:24px;">
            <p style="color:#666;font-size:14px;margin-bottom:16px;">
                {len(items)} action item{'s' if len(items) != 1 else ''} extracted
            </p>
            {items_html}
        </div>
        
        <div style="border-top:1px solid #e0e0e0;padding-top:16px;margin-top:24px;font-size:12px;color:#999;">
            <p>This summary was automatically generated. Please review for accuracy before acting on these items.</p>
        </div>
    </body>
    </html>
    """
    
    return html


# =============================================================================
# Slack Notifications
# =============================================================================

def send_action_items_slack(
    meeting_topic: str,
    action_items: list[dict],
    host_email: str,
    escalated: bool = False,
    channel: Optional[str] = None
) -> bool:
    """
    Send action items summary to Slack.
    
    Args:
        meeting_topic: Meeting title
        action_items: List of extracted action items
        host_email: Meeting host's email
        escalated: Whether Opus was used
        channel: Slack channel (uses default if not specified)
        
    Returns:
        True if message sent successfully
    """
    if not NotifierConfig.SLACK_ENABLED:
        logger.info("Slack notifications disabled")
        return False
    
    if not NotifierConfig.SLACK_WEBHOOK_URL:
        logger.warning("Slack webhook URL not configured")
        return False
    
    try:
        # Build Slack message blocks
        blocks = _build_slack_blocks(meeting_topic, action_items, host_email, escalated)
        
        payload = {
            "channel": channel or NotifierConfig.SLACK_DEFAULT_CHANNEL,
            "blocks": blocks,
            "text": f"Action Items: {meeting_topic}"  # Fallback text
        }
        
        response = requests.post(
            NotifierConfig.SLACK_WEBHOOK_URL,
            json=payload,
            timeout=10
        )
        
        if response.status_code == 200:
            logger.info(f"Slack message sent for: {meeting_topic}")
            return True
        else:
            logger.error(f"Slack API error: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        logger.error(f"Failed to send Slack message: {e}")
        return False


def _build_slack_blocks(
    topic: str,
    items: list[dict],
    host_email: str,
    escalated: bool
) -> list[dict]:
    """Build Slack Block Kit message."""
    
    blocks = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": f"📋 Action Items: {topic[:100]}",
                "emoji": True
            }
        },
        {
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": f"*Host:* {host_email} | *Items:* {len(items)}"
                }
            ]
        },
        {"type": "divider"}
    ]
    
    if escalated:
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "⚠️ *This meeting contained sensitive content and received enhanced review.*"
            }
        })
    
    if not items:
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": "_No action items were identified in this meeting._"
            }
        })
    else:
        for item in items[:10]:  # Limit to 10 items for Slack
            priority_emoji = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(item['priority'], "⚪")
            review_flag = " ⚠️" if item.get('requires_human_review') else ""
            
            blocks.append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"{priority_emoji} *{item['assignee']}*{review_flag}\n{item['task']}\n_Due: {item.get('due_date') or 'Not specified'}_"
                }
            })
        
        if len(items) > 10:
            blocks.append({
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": f"_...and {len(items) - 10} more items (see email for full list)_"
                    }
                ]
            })
    
    blocks.append({"type": "divider"})
    blocks.append({
        "type": "context",
        "elements": [
            {
                "type": "mrkdwn",
                "text": "🤖 _Auto-generated by Meeting Action Extractor_"
            }
        ]
    })
    
    return blocks


# =============================================================================
# Combined Notification
# =============================================================================

def send_notifications(
    to_email: str,
    meeting_topic: str,
    action_items: list[dict],
    escalated: bool = False,
    cost: float = 0.0,
    slack_channel: Optional[str] = None
) -> dict:
    """
    Send notifications via all configured channels.
    
    Args:
        to_email: Primary recipient email
        meeting_topic: Meeting title
        action_items: Extracted action items
        escalated: Whether enhanced review was used
        cost: Processing cost
        slack_channel: Optional Slack channel override
        
    Returns:
        Dict with status of each channel
    """
    results = {
        "email": False,
        "slack": False
    }
    
    # Send email
    results["email"] = send_action_items_email(
        to_email=to_email,
        meeting_topic=meeting_topic,
        action_items=action_items,
        escalated=escalated,
        cost=cost
    )
    
    # Send Slack
    results["slack"] = send_action_items_slack(
        meeting_topic=meeting_topic,
        action_items=action_items,
        host_email=to_email,
        escalated=escalated,
        channel=slack_channel
    )
    
    logger.info(f"Notifications sent - Email: {results['email']}, Slack: {results['slack']}")
    
    return results


# =============================================================================
# Test
# =============================================================================

if __name__ == "__main__":
    # Test with mock data
    test_items = [
        {
            "id": "AI-001",
            "assignee": "John Smith",
            "task": "Prepare the quarterly presentation slides",
            "due_date": "2025-01-25",
            "priority": "high",
            "confidence": "high"
        },
        {
            "id": "AI-002",
            "assignee": "Sarah Chen",
            "task": "Review the API documentation and provide feedback",
            "due_date": "2025-01-22",
            "priority": "medium",
            "confidence": "high",
            "requires_human_review": True
        }
    ]
    
    # Print HTML preview
    html = _build_html_email("Weekly Team Standup", test_items, escalated=False)
    print("HTML Email Preview:")
    print("=" * 60)
    print(html)
    
    # Print text preview
    print("\n\nText Email Preview:")
    print("=" * 60)
    text = _build_text_email("Weekly Team Standup", test_items, escalated=False)
    print(text)
