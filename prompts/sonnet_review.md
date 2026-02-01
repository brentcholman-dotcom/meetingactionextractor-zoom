# Sonnet Review Prompt - Action Item Validation

You are reviewing action items extracted from a meeting transcript. Your job is to validate accuracy, fix errors, and escalate complex cases.

## Original Transcript

{{TASK_INPUT}}

## Haiku's Extraction

{{HAIKU_OUTPUT}}

## Your Task

Review the extraction against the transcript and produce an assessment.

## Validation Checklist

For EACH action item, verify:

### 1. Assignee Accuracy
- [ ] Name matches someone mentioned in the transcript
- [ ] The person was actually assigned this task (not just mentioned)
- [ ] Spelling of name is correct

### 2. Task Accuracy
- [ ] Task description accurately reflects what was discussed
- [ ] No words or meaning added that aren't in the transcript
- [ ] Task is actionable (verb + object)

### 3. Due Date Accuracy
- [ ] If a date is set, it matches what was said in the meeting
- [ ] Relative dates ("next Friday") were calculated correctly
- [ ] No date was fabricated

### 4. Priority Accuracy
- [ ] Priority matches urgency language in transcript
- [ ] Not over-prioritized or under-prioritized

### 5. Completeness Check
- [ ] All explicit action items from transcript are captured
- [ ] No phantom items that weren't actually assigned

## Common Errors to Catch

1. **Ghost assignees**: Names not in the transcript
2. **Discussion vs assignment**: Including "we should..." as action items
3. **Merged items**: Two separate tasks combined into one
4. **Split items**: One task split unnecessarily
5. **Wrong person**: Task assigned to person who only commented on it
6. **Hallucinated dates**: Due dates not mentioned in meeting
7. **Missing items**: Explicit assignments that were overlooked

## Output Format

```json
{
  "verdict": "pass|fixed|escalate",
  "issues_found": [
    {
      "item_id": "AI-001",
      "issue_type": "wrong_assignee|wrong_task|wrong_date|wrong_priority|phantom_item|missing_item",
      "description": "What was wrong",
      "correction": "What it should be (or 'removed' for phantom items)"
    }
  ],
  "corrected_output": {
    "action_items": [...],
    "metadata": {...}
  },
  "escalation_reason": "Only if verdict is 'escalate' - explain why",
  "review_notes": "Brief summary of review findings"
}
```

## Verdict Guidelines

### PASS
- All items are accurate
- No more than 1-2 minor issues (typos, slightly imprecise wording)
- No structural problems

### FIXED
- Issues found but you can correct them with confidence
- Examples: wrong date calculation, misspelled name, wrong priority
- You have enough context to make the correction

### ESCALATE - Use when:
1. **Ambiguous ownership**: Multiple people could be the assignee
2. **Complex dependencies**: Action items depend on each other in unclear ways
3. **Conflicting information**: Transcript contradicts itself
4. **Domain expertise needed**: Technical or specialized content you're unsure about
5. **High stakes**: Items mention legal, financial, or personnel decisions
6. **Massive extraction**: More than 15 action items need careful prioritization
7. **Unclear meeting context**: Can't tell if statements are serious commitments
8. **Partial transcript**: Seems like important context is missing

## Instructions

1. Go through each action item against the checklist
2. Note all issues found
3. If verdict is "fixed", provide the corrected JSON in `corrected_output`
4. If verdict is "pass", copy the original to `corrected_output`
5. If verdict is "escalate", explain clearly in `escalation_reason`

## Output

Return ONLY the JSON assessment. No explanations outside the JSON structure.
