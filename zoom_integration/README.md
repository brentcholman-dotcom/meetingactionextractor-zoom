# Zoom Integration for Meeting Action Extractor

Automated pipeline that processes Zoom meeting transcripts and extracts action items using the tiered Haiku → Sonnet → Opus workflow.

## Architecture

```
┌──────────────────────────────────────────────────────────────────────────┐
│                         ZOOM → ACTION ITEMS PIPELINE                      │
└──────────────────────────────────────────────────────────────────────────┘

  Zoom Meeting          Webhook              Transcript           Pipeline
      Ends              Server               Fetcher             (H→S→O)
        │                  │                    │                   │
        │   transcript.    │   fetch via        │   extract         │
        │   completed      │   Zoom API         │   action items    │
        ▼                  ▼                    ▼                   ▼
   ┌─────────┐       ┌──────────┐        ┌──────────┐        ┌──────────┐
   │  Zoom   │──────►│  Flask   │───────►│  Zoom    │───────►│ Haiku →  │
   │  Cloud  │       │  Server  │        │  Client  │        │ Sonnet → │
   └─────────┘       └──────────┘        └──────────┘        │ (Opus)   │
                          │                                   └────┬─────┘
                          │ verify signature                       │
                          │ check timestamp                        │
                          │ log audit trail                        ▼
                                                             ┌──────────┐
                                                             │ Notifier │
                                                             │ Email +  │
                                                             │ Slack    │
                                                             └──────────┘
```

## Security Features

| Feature | Description |
|---------|-------------|
| **HMAC Signature Verification** | Every webhook request is verified using Zoom's v0 signature scheme |
| **Timestamp Validation** | Requests older than 5 minutes are rejected (prevents replay attacks) |
| **IP Allowlist** | Optional allowlist of Zoom's published IP ranges |
| **Audit Logging** | All requests logged with source IP, event type, and outcome |
| **Credential Isolation** | All secrets loaded from environment variables |
| **Minimal Scopes** | Only `recording:read` scope required |

---

## Setup Instructions

### 1. Create Zoom Server-to-Server OAuth App

1. Go to [Zoom Marketplace](https://marketplace.zoom.us/)
2. Click **Develop** → **Build App**
3. Choose **Server-to-Server OAuth**
4. Fill in app details:
   - App Name: "Meeting Action Extractor"
   - Company Name: Your company
5. Note your credentials:
   - **Account ID**
   - **Client ID**
   - **Client Secret**
6. Add scopes:
   - `recording:read` (required)
   - `user:read` (optional, for participant info)
7. Activate the app

### 2. Configure Webhook

1. In your Zoom app settings, go to **Feature** → **Event Subscriptions**
2. Click **Add Event Subscription**
3. Set:
   - Subscription name: "Transcript Events"
   - Event notification endpoint URL: `https://your-server.com/zoom/webhook`
4. Add events:
   - `recording.transcript_completed`
   - `recording.completed` (optional)
5. Copy the **Secret Token** (for webhook signature verification)
6. Click **Save**

### 3. Set Environment Variables

```bash
# Zoom credentials (from Step 1)
export ZOOM_ACCOUNT_ID="your-account-id"
export ZOOM_CLIENT_ID="your-client-id"
export ZOOM_CLIENT_SECRET="your-client-secret"
export ZOOM_WEBHOOK_SECRET_TOKEN="your-webhook-secret"

# Anthropic API key
export ANTHROPIC_API_KEY="your-anthropic-key"

# Email settings (optional)
export EMAIL_ENABLED="true"
export SMTP_HOST="smtp.gmail.com"
export SMTP_PORT="587"
export SMTP_USER="your-email@gmail.com"
export SMTP_PASSWORD="your-app-password"
export EMAIL_FROM="noreply@yourcompany.com"
export EMAIL_FROM_NAME="Meeting Action Extractor"

# Slack settings (optional)
export SLACK_ENABLED="false"
export SLACK_WEBHOOK_URL="https://hooks.slack.com/services/..."
export SLACK_DEFAULT_CHANNEL="#meeting-actions"

# Security settings
export TIMESTAMP_TOLERANCE="300"  # 5 minutes
export ENABLE_IP_ALLOWLIST="false"  # Set to "true" in production
```

### 4. Install Dependencies

```bash
pip install flask requests anthropic
```

### 5. Run the Server

**Development:**
```bash
cd zoom_integration
python webhook_server.py
```

**Production (with Gunicorn):**
```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 webhook_server:app
```

### 6. Expose to Internet

For Zoom to reach your webhook, you need a public URL.

**Option A: ngrok (for testing)**
```bash
ngrok http 5000
# Use the https URL in Zoom webhook settings
```

**Option B: Deploy to cloud**
- AWS Lambda + API Gateway
- Google Cloud Run
- Azure Functions
- Any VPS with HTTPS

---

## File Structure

```
zoom_integration/
├── webhook_server.py      # Main Flask app with security
├── zoom_client.py         # Zoom API client
├── pipeline_runner.py     # Connects to extraction orchestrator
├── notifier.py            # Email + Slack delivery
└── README.md              # This file
```

---

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check for load balancers |
| `/zoom/webhook` | POST | Zoom webhook receiver |

---

## Environment Variables Reference

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `ZOOM_ACCOUNT_ID` | Yes | - | Zoom account ID |
| `ZOOM_CLIENT_ID` | Yes | - | OAuth client ID |
| `ZOOM_CLIENT_SECRET` | Yes | - | OAuth client secret |
| `ZOOM_WEBHOOK_SECRET_TOKEN` | Yes | - | Webhook signature secret |
| `ANTHROPIC_API_KEY` | Yes | - | Claude API key |
| `TIMESTAMP_TOLERANCE` | No | 300 | Max age of requests (seconds) |
| `ENABLE_IP_ALLOWLIST` | No | false | Check Zoom IP ranges |
| `EMAIL_ENABLED` | No | true | Enable email notifications |
| `SMTP_HOST` | No | smtp.gmail.com | SMTP server |
| `SMTP_PORT` | No | 587 | SMTP port |
| `SMTP_USER` | No | - | SMTP username |
| `SMTP_PASSWORD` | No | - | SMTP password |
| `EMAIL_FROM` | No | noreply@example.com | Sender address |
| `SLACK_ENABLED` | No | false | Enable Slack notifications |
| `SLACK_WEBHOOK_URL` | No | - | Slack incoming webhook URL |

---

## Security Checklist for Production

- [ ] HTTPS enabled (required by Zoom)
- [ ] Environment variables in secrets manager (not in code)
- [ ] `ENABLE_IP_ALLOWLIST=true`
- [ ] Firewall allows only HTTPS inbound
- [ ] Audit logs shipped to SIEM
- [ ] Rate limiting enabled (nginx/cloud provider)
- [ ] Error messages don't leak internal details
- [ ] Regular rotation of API credentials

---

## Testing

### Validate Webhook Signature Locally

```python
from webhook_server import verify_zoom_signature

# Test with known values
body = b'{"event":"test"}'
timestamp = "1234567890"
signature = "v0=..."  # From Zoom

is_valid = verify_zoom_signature(body, timestamp, signature)
print(f"Signature valid: {is_valid}")
```

### Mock Webhook Event

```bash
curl -X POST http://localhost:5000/zoom/webhook \
  -H "Content-Type: application/json" \
  -H "x-zm-signature: v0=test" \
  -H "x-zm-request-timestamp: $(date +%s)" \
  -d '{"event":"recording.transcript_completed","payload":{"object":{"id":"123","host_email":"test@example.com","topic":"Test Meeting"}}}'
```

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| "Invalid signature" | Check `ZOOM_WEBHOOK_SECRET_TOKEN` matches Zoom app settings |
| "Invalid timestamp" | Ensure server clock is synchronized (NTP) |
| "IP not in allowlist" | Verify Zoom IP ranges are current, or disable allowlist for testing |
| "Token request failed" | Verify OAuth credentials and account ID |
| "No transcript found" | Ensure cloud recording + audio transcript is enabled in Zoom settings |

---

## Cost Estimation

| Component | Cost per Meeting |
|-----------|------------------|
| Haiku extraction | ~$0.001 |
| Sonnet review | ~$0.005 |
| Opus escalation (5% of meetings) | ~$0.01 × 0.05 = $0.0005 |
| **Average total** | **~$0.007** |

For 200 meetings/month: **~$1.40/month** in API costs

---

## License

MIT
