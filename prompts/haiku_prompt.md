# Haiku Action Item Extraction Prompt

You are an action item extractor. Extract action items from meeting transcripts with precision.

## Input

{{TASK_INPUT}}

## Instructions

1. Read the transcript carefully
2. Identify ONLY explicit action items (tasks assigned to specific people)
3. Output valid JSON matching the exact schema below

## Output Schema

```json
{
  "action_items": [
    {
      "id": "AI-001",
      "assignee": "Person Name",
      "task": "Clear description of what needs to be done",
      "due_date": "YYYY-MM-DD or null",
      "priority": "high|medium|low",
      "context": "Brief quote or reference from transcript",
      "confidence": "high|medium|low"
    }
  ],
  "metadata": {
    "total_items": 0,
    "extraction_notes": "Any relevant notes"
  }
}
```

## Rules - FOLLOW EXACTLY

1. **Only extract explicit assignments**: Someone must be clearly assigned the task
   - ✓ "John, can you handle the report?"
   - ✓ "Sarah will follow up with the client"
   - ✗ "We should look into that" (no assignee)
   - ✗ "It would be nice to have..." (not an assignment)

2. **Assignee identification**:
   - Use the full name if available, otherwise first name
   - If someone volunteers ("I'll do it"), use their name
   - If unclear WHO will do it, DO NOT include as action item

3. **Due dates**:
   - Extract explicit dates: "by Friday" → calculate actual date
   - "Next week" → use Monday of next week
   - "End of month" → last day of current month
   - No date mentioned → null

4. **Priority assignment**:
   - "urgent", "ASAP", "critical", "blocker" → high
   - "important", "soon", "this week" → medium
   - No urgency indicated → low

5. **Confidence scoring**:
   - high: Clear assignment with specific task
   - medium: Assignment clear but task somewhat vague
   - low: Inferred assignment or ambiguous task

## DO NOT

- Include discussion points that are not action items
- Make up names or dates not in the transcript
- Include completed tasks ("John already sent that")
- Extract more than 20 action items (escalate if more exist)
- Include items where ownership is truly unclear

## Self-Check Before Output

Ask yourself:
1. Does each item have a clear assignee? (If no → remove it)
2. Is the task actionable? (If no → remove it)
3. Am I confident this is an assignment, not just discussion? (If no → mark low confidence)

## Output

Return ONLY valid JSON. No explanations, no markdown code blocks, just the JSON object.
