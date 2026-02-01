# Meeting Action Item Extractor

A tiered model orchestration system for extracting action items from meeting transcripts using Claude's Haiku, Sonnet, and Opus models.

## Architecture

```
┌─────────────────┐
│  Meeting        │
│  Transcript     │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Haiku 4.5      │  ← Fast extraction ($5/1M tokens)
│  Initial Pass   │    ~70% of tasks complete here
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Sonnet 4.5     │  ← Validation & fixes ($15/1M tokens)
│  Review Stage   │    Catches errors, confirms accuracy
└────────┬────────┘
         │
    ┌────┴────┐
    │ Escalate? │
    └────┬────┘
         │ Yes (rare)
         ▼
┌─────────────────┐
│  Opus 4.5       │  ← Complex judgment ($25/1M tokens)
│  Deep Analysis  │    <5% of tasks need this
└─────────────────┘
```

## Project Structure

```
meeting-action-extractor/
├── prompts/
│   ├── haiku_prompt.md      # Constrained extraction prompt
│   ├── sonnet_review.md     # Validation/correction prompt
│   └── opus_escalation.md   # Deep reasoning prompt
├── config/
│   ├── escalation_rules.json    # When to escalate
│   └── validation_schema.json   # Output verification
├── src/
│   └── orchestrator.py      # Main orchestration logic
├── tests/
│   └── test_extraction.py   # Test script with samples
└── README.md
```

## Quick Start

### 1. Install Dependencies

```bash
pip install anthropic
```

### 2. Run Mock Test (No API Key)

```bash
cd meeting-action-extractor
python tests/test_extraction.py
```

This runs the full pipeline with mock responses to demonstrate the system.

### 3. Run Real Test (With API Key)

```bash
python tests/test_extraction.py --api-key YOUR_API_KEY
```

### 4. Use Custom Transcript

```bash
python tests/test_extraction.py --api-key YOUR_KEY --transcript path/to/meeting.txt
```

## Usage in Code

```python
from src.orchestrator import ActionExtractorOrchestrator

# Initialize
orchestrator = ActionExtractorOrchestrator(
    api_key="your-anthropic-key",
    prompts_dir="prompts",
    config_dir="config"
)

# Extract action items
result = orchestrator.extract_action_items(
    task_id="meeting-001",
    transcript=your_transcript_text
)

# Access results
print(f"Found {len(result.final_output['action_items'])} action items")
print(f"Escalated: {result.escalated}")
print(f"Cost: ${result.total_cost:.6f}")

for item in result.final_output['action_items']:
    print(f"{item['assignee']}: {item['task']} (due: {item['due_date']})")
```

## Cost Analysis

### Traditional Approach (Opus-only)

```
1000 transcripts × 2000 tokens average × $25/1M = $50.00
```

### Tiered Approach

| Stage | % Tasks | Tokens | Cost/1M | Total |
|-------|---------|--------|---------|-------|
| Opus planning (one-time) | - | 5000 | $25 | $0.125 |
| Haiku extraction | 100% | 2000 | $5 | $10.00 |
| Sonnet review | 100% | 1500 | $15 | $22.50 |
| Opus escalation | 5% | 2500 | $25 | $3.125 |

**Total for 1000 transcripts: ~$35.75**

**Savings: ~28% compared to Opus-only**

*Note: Actual savings depend on your escalation rate. Lower escalation = more savings.*

## Escalation Triggers

The system automatically escalates to Opus when it detects:

1. **High-stakes content**: Legal, financial, HR, or security matters
2. **Ambiguous ownership**: Multiple people could own the task
3. **Complex dependencies**: Tasks with sequence requirements
4. **Low confidence cluster**: >30% of items marked uncertain
5. **Volume threshold**: >15 action items need prioritization

See `config/escalation_rules.json` for full configuration.

## Output Format

### Action Item Schema

```json
{
  "id": "AI-001",
  "assignee": "John Smith",
  "task": "Prepare quarterly report presentation",
  "due_date": "2025-01-25",
  "priority": "high",
  "context": "John, can you have the Q4 report ready by Friday?",
  "confidence": "high"
}
```

### Extended Fields (Opus escalation)

```json
{
  "opus_notes": "Assigned based on role authority",
  "requires_human_review": true,
  "dependencies": ["AI-002", "AI-003"]
}
```

## Customization

### Adjust Escalation Sensitivity

Edit `config/escalation_rules.json`:

- Add/remove `auto_escalate_patterns` for domain-specific triggers
- Modify `never_escalate_for` to reduce unnecessary escalations
- Tune thresholds like `low_confidence_cluster` ratio

### Modify Extraction Rules

Edit `prompts/haiku_prompt.md`:

- Add domain-specific action item patterns
- Adjust priority assignment rules
- Change output format if needed

### Change Validation

Edit `config/validation_schema.json`:

- Add required fields
- Modify format checks
- Add content rules

## Feedback Loop

The orchestrator logs all extractions for improvement:

```python
# Get summary
summary = orchestrator.get_cost_summary()
print(f"Escalation rate: {summary['escalation_rate']}%")

# Export for analysis
orchestrator.export_results("feedback_log.json")
```

Feed high-escalation patterns back to improve prompts.

## License

MIT
