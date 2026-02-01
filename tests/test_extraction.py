"""
Test Script for Meeting Action Item Extractor

This script demonstrates the tiered extraction system with:
1. A sample meeting transcript
2. Mock API responses (for testing without API key)
3. Real API testing (when API key is provided)

Usage:
    # Demo mode (no API key needed)
    python test_extraction.py
    
    # Real API mode
    python test_extraction.py --api-key YOUR_KEY
    
    # Test with custom transcript
    python test_extraction.py --api-key YOUR_KEY --transcript path/to/file.txt
"""

import argparse
import json
import sys
import time
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

# Add src and parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent))


# Sample meeting transcript for testing
SAMPLE_TRANSCRIPT = """
Weekly Product Team Standup - January 20, 2025

Attendees: John Smith (PM), Sarah Chen (Engineering Lead), Mike Johnson (Designer), 
Lisa Park (QA), Tom Wilson (Backend Dev), Amy Rodriguez (Frontend Dev)

---

John: Alright everyone, let's get started. First up, where are we on the dashboard redesign?

Mike: The mockups are done. I'll send them to Sarah for engineering review by end of day today.

Sarah: Great, Mike. Once I get those, I can start the technical spec. Amy, can you start 
looking at the component library we discussed? We'll need those new chart components.

Amy: Sure, I'll start on the chart components. When do you need them by?

Sarah: Let's say next Friday, the 31st. That gives us time to iterate.

John: Perfect. Tom, what about the API work for the new analytics endpoint?

Tom: I'm about 70% done. Should be ready for testing by Wednesday. Lisa, can you 
prepare the test cases once I'm done?

Lisa: Absolutely. I'll have the test plan ready by Thursday so we can start QA on Friday.

John: Speaking of testing, we need someone to coordinate with the Acme client on their 
UAT feedback. Sarah, can you handle that?

Sarah: Actually, I'm pretty swamped with the technical planning. Can Mike take it since 
he has the design relationship with them?

Mike: Yeah, I can reach out to Acme. I'll set up a call for early next week.

John: Thanks Mike. One more thing - we have the board presentation coming up on February 5th. 
I'll need everyone's input for the quarterly metrics. Can each of you send me your team's 
highlights by January 28th? This is important for the funding discussion.

Tom: Will do.
Amy: Got it.
Lisa: Sure thing.
Mike: Yep.
Sarah: I'll have engineering metrics ready.

John: Last item - Tom, I noticed the staging server has been slow. Can you look into that 
when you get a chance? Not urgent but it's affecting our demos.

Tom: I'll add it to my list. Probably a memory issue, I'll check this week.

John: Great. Any blockers anyone wants to raise?

Lisa: Just waiting on access to the new testing environment. IT said they'd have it ready 
by tomorrow but I haven't heard back.

John: I'll follow up with IT today about Lisa's access. Anything else? 

[silence]

John: Alright, good meeting everyone. Talk next week!

---
Meeting ended at 10:32 AM
"""


# A more complex transcript that should trigger escalation
COMPLEX_TRANSCRIPT = """
Emergency Leadership Meeting - January 20, 2025

Attendees: CEO Jennifer Walsh, CFO Robert Kim, General Counsel David Martinez,
VP HR Patricia Moore, CTO Sarah Chen

---

Jennifer: Thanks for joining on short notice. We have a sensitive situation. Robert, 
can you brief everyone?

Robert: We've discovered some irregularities in the Q3 financial reports. Someone needs 
to conduct an internal audit immediately. David, this might have legal implications.

David: I agree. We should probably engage outside counsel as well. Patricia, we may need 
to put certain employees on administrative leave pending investigation.

Patricia: I'll work with David on that. We need to be careful about the termination 
process if it comes to that. Should we involve the board?

Jennifer: Yes, I'll brief the board chair by end of day. Robert, can you or someone on 
your team prepare a preliminary findings document?

Robert: I can have my team start, but given the sensitivity, should this go through legal first?

David: Everything should go through me before it leaves the building. Actually, given the 
potential securities implications, we might need to consider disclosure requirements.

Jennifer: Let's table the disclosure discussion until we know more. For now, priorities are:
1. Someone needs to secure all relevant financial records
2. We need outside forensic accountants
3. HR needs to review who had access to the systems

Patricia: Should we also loop in IT security? If there's been any data breach...

Sarah: I can have my team do a security audit. But if this involves potential fraud, 
we should probably get law enforcement involved at some point.

David: Hold off on law enforcement until I assess our obligations. Jennifer, we may want 
to discuss this at the board level given the merger implications.

Jennifer: Good point about the merger. We should... actually, let's take this offline. 
Too many moving pieces. David and Robert, can we meet in my office in 30 minutes to 
figure out next steps?

Robert: Yes.
David: I'll be there.

Jennifer: Everyone else, please don't discuss this outside this room until we have a plan.

---
Meeting ended abruptly
"""


@dataclass
class MockResponse:
    """Mock response object to simulate API response."""
    content: list
    usage: 'MockUsage'
    id: str = "mock-id"
    model: str = "mock-model"


@dataclass
class MockUsage:
    """Mock usage stats."""
    input_tokens: int = 500
    output_tokens: int = 300


@dataclass
class MockContent:
    """Mock content block."""
    text: str


class MockAnthropicClient:
    """
    Mock Anthropic client for testing without API calls.
    
    Provides realistic responses based on the transcript content.
    """
    
    def __init__(self):
        self.call_count = 0
    
    def create(self, model: str, max_tokens: int, messages: list) -> MockResponse:
        """Simulate API call based on model and prompt content."""
        self.call_count += 1
        prompt = messages[0]["content"]
        
        # Determine which stage based on prompt structure
        if "{{SONNET_ASSESSMENT}}" not in prompt and "{{HAIKU_OUTPUT}}" not in prompt:
            # This is Haiku - initial extraction
            response_text = self._generate_haiku_response(prompt)
        elif "{{SONNET_ASSESSMENT}}" not in prompt:
            # This is Sonnet - review
            response_text = self._generate_sonnet_response(prompt)
        else:
            # This is Opus - escalation
            response_text = self._generate_opus_response(prompt)
        
        return MockResponse(
            content=[MockContent(text=response_text)],
            usage=MockUsage()
        )
    
    def _generate_haiku_response(self, prompt: str) -> str:
        """Generate mock Haiku extraction based on transcript."""
        
        # Check if it's the complex/legal transcript
        if "irregularities" in prompt.lower() or "legal" in prompt.lower():
            return json.dumps({
                "action_items": [
                    {
                        "id": "AI-001",
                        "assignee": "Robert Kim",
                        "task": "Conduct internal audit of Q3 financial reports",
                        "due_date": None,
                        "priority": "high",
                        "context": "We've discovered some irregularities in the Q3 financial reports",
                        "confidence": "medium"
                    },
                    {
                        "id": "AI-002",
                        "assignee": "David Martinez",
                        "task": "Engage outside counsel for potential legal implications",
                        "due_date": None,
                        "priority": "high",
                        "context": "this might have legal implications",
                        "confidence": "medium"
                    },
                    {
                        "id": "AI-003",
                        "assignee": "Patricia Moore",
                        "task": "Work with legal on potential administrative leave process",
                        "due_date": None,
                        "priority": "high",
                        "context": "we may need to put certain employees on administrative leave",
                        "confidence": "low"
                    },
                    {
                        "id": "AI-004",
                        "assignee": "Jennifer Walsh",
                        "task": "Brief the board chair",
                        "due_date": "2025-01-20",
                        "priority": "high",
                        "context": "I'll brief the board chair by end of day",
                        "confidence": "high"
                    },
                    {
                        "id": "AI-005",
                        "assignee": "Sarah Chen",
                        "task": "Conduct IT security audit",
                        "due_date": None,
                        "priority": "high",
                        "context": "I can have my team do a security audit",
                        "confidence": "medium"
                    }
                ],
                "metadata": {
                    "total_items": 5,
                    "extraction_notes": "Multiple high-priority items with legal and security implications"
                }
            }, indent=2)
        
        # Regular meeting transcript
        return json.dumps({
            "action_items": [
                {
                    "id": "AI-001",
                    "assignee": "Mike Johnson",
                    "task": "Send dashboard mockups to Sarah for engineering review",
                    "due_date": "2025-01-20",
                    "priority": "high",
                    "context": "I'll send them to Sarah for engineering review by end of day today",
                    "confidence": "high"
                },
                {
                    "id": "AI-002", 
                    "assignee": "Amy Rodriguez",
                    "task": "Start working on new chart components for component library",
                    "due_date": "2025-01-31",
                    "priority": "medium",
                    "context": "Amy, can you start looking at the component library... Let's say next Friday, the 31st",
                    "confidence": "high"
                },
                {
                    "id": "AI-003",
                    "assignee": "Tom Wilson",
                    "task": "Complete API work for new analytics endpoint",
                    "due_date": "2025-01-22",
                    "priority": "high",
                    "context": "Should be ready for testing by Wednesday",
                    "confidence": "high"
                },
                {
                    "id": "AI-004",
                    "assignee": "Lisa Park",
                    "task": "Prepare test cases for analytics endpoint",
                    "due_date": "2025-01-23",
                    "priority": "medium",
                    "context": "I'll have the test plan ready by Thursday",
                    "confidence": "high"
                },
                {
                    "id": "AI-005",
                    "assignee": "Mike Johnson",
                    "task": "Coordinate UAT feedback with Acme client",
                    "due_date": "2025-01-27",
                    "priority": "medium",
                    "context": "I can reach out to Acme. I'll set up a call for early next week",
                    "confidence": "high"
                },
                {
                    "id": "AI-006",
                    "assignee": "John Smith",
                    "task": "Follow up with IT about Lisa's testing environment access",
                    "due_date": "2025-01-20",
                    "priority": "medium",
                    "context": "I'll follow up with IT today about Lisa's access",
                    "confidence": "high"
                },
                {
                    "id": "AI-007",
                    "assignee": "Tom Wilson",
                    "task": "Investigate staging server performance issues",
                    "due_date": None,
                    "priority": "low",
                    "context": "Tom, I noticed the staging server has been slow. Can you look into that when you get a chance?",
                    "confidence": "high"
                },
                {
                    "id": "AI-008",
                    "assignee": "All team members",
                    "task": "Submit team highlights for board presentation",
                    "due_date": "2025-01-28",
                    "priority": "high",
                    "context": "Can each of you send me your team's highlights by January 28th? This is important for the funding discussion",
                    "confidence": "high"
                }
            ],
            "metadata": {
                "total_items": 8,
                "extraction_notes": "Weekly standup with clear action items and deadlines"
            }
        }, indent=2)
    
    def _generate_sonnet_response(self, prompt: str) -> str:
        """Generate mock Sonnet review response."""
        
        # Check if it should escalate (legal/financial content)
        if "irregularities" in prompt.lower() or "legal" in prompt.lower():
            return json.dumps({
                "verdict": "escalate",
                "issues_found": [
                    {
                        "item_id": "AI-001",
                        "issue_type": "high_stakes",
                        "description": "Financial audit with potential fraud implications",
                        "correction": "Requires senior review"
                    },
                    {
                        "item_id": "AI-003",
                        "issue_type": "ambiguous_ownership",
                        "description": "Unclear if Patricia acts alone or with David",
                        "correction": "Need clarification"
                    }
                ],
                "corrected_output": None,
                "escalation_reason": "High-stakes legal and financial matters requiring careful judgment. Multiple items involve potential termination, securities law, and merger implications.",
                "review_notes": "This meeting involves sensitive legal, financial, and HR matters that require Opus-level review."
            }, indent=2)
        
        # Regular meeting - pass with minor note
        return json.dumps({
            "verdict": "pass",
            "issues_found": [],
            "corrected_output": {
                "action_items": [
                    {
                        "id": "AI-001",
                        "assignee": "Mike Johnson",
                        "task": "Send dashboard mockups to Sarah for engineering review",
                        "due_date": "2025-01-20",
                        "priority": "high",
                        "context": "I'll send them to Sarah for engineering review by end of day today",
                        "confidence": "high"
                    },
                    {
                        "id": "AI-002",
                        "assignee": "Amy Rodriguez", 
                        "task": "Start working on new chart components for component library",
                        "due_date": "2025-01-31",
                        "priority": "medium",
                        "context": "Let's say next Friday, the 31st",
                        "confidence": "high"
                    },
                    {
                        "id": "AI-003",
                        "assignee": "Tom Wilson",
                        "task": "Complete API work for new analytics endpoint",
                        "due_date": "2025-01-22",
                        "priority": "high",
                        "context": "Should be ready for testing by Wednesday",
                        "confidence": "high"
                    },
                    {
                        "id": "AI-004",
                        "assignee": "Lisa Park",
                        "task": "Prepare test cases for analytics endpoint",
                        "due_date": "2025-01-23",
                        "priority": "medium",
                        "context": "I'll have the test plan ready by Thursday",
                        "confidence": "high"
                    },
                    {
                        "id": "AI-005",
                        "assignee": "Mike Johnson",
                        "task": "Set up UAT feedback call with Acme client",
                        "due_date": "2025-01-27",
                        "priority": "medium",
                        "context": "I'll set up a call for early next week",
                        "confidence": "high"
                    },
                    {
                        "id": "AI-006",
                        "assignee": "John Smith",
                        "task": "Follow up with IT about Lisa's testing environment access",
                        "due_date": "2025-01-20",
                        "priority": "medium",
                        "context": "I'll follow up with IT today",
                        "confidence": "high"
                    },
                    {
                        "id": "AI-007",
                        "assignee": "Tom Wilson",
                        "task": "Investigate staging server performance issues",
                        "due_date": None,
                        "priority": "low",
                        "context": "Not urgent but it's affecting our demos",
                        "confidence": "high"
                    },
                    {
                        "id": "AI-008",
                        "assignee": "All team members",
                        "task": "Submit team highlights for quarterly board presentation",
                        "due_date": "2025-01-28",
                        "priority": "high",
                        "context": "This is important for the funding discussion",
                        "confidence": "high"
                    }
                ],
                "metadata": {
                    "total_items": 8,
                    "extraction_notes": "All items verified against transcript"
                }
            },
            "review_notes": "Extraction is accurate. All assignees verified in transcript. Dates and priorities match context."
        }, indent=2)
    
    def _generate_opus_response(self, prompt: str) -> str:
        """Generate mock Opus escalation response."""
        return json.dumps({
            "resolution": {
                "action_items": [
                    {
                        "id": "AI-001",
                        "assignee": "Robert Kim",
                        "task": "Conduct preliminary internal audit of Q3 financial reports with CFO team",
                        "due_date": "2025-01-22",
                        "priority": "high",
                        "context": "irregularities in the Q3 financial reports",
                        "confidence": "high",
                        "opus_notes": "Assigned 48-hour timeline given urgency. CFO team should handle initial assessment.",
                        "requires_human_review": True,
                        "dependencies": []
                    },
                    {
                        "id": "AI-002",
                        "assignee": "David Martinez",
                        "task": "Engage outside counsel specializing in securities law",
                        "due_date": "2025-01-21",
                        "priority": "high",
                        "context": "potential securities implications",
                        "confidence": "high",
                        "opus_notes": "Outside counsel engagement should precede any disclosure decisions.",
                        "requires_human_review": True,
                        "dependencies": []
                    },
                    {
                        "id": "AI-003",
                        "assignee": "Patricia Moore",
                        "task": "Prepare administrative leave protocols in coordination with legal",
                        "due_date": "2025-01-23",
                        "priority": "high",
                        "context": "put certain employees on administrative leave pending investigation",
                        "confidence": "medium",
                        "opus_notes": "HR action contingent on legal guidance. Do not execute without AI-002 completion.",
                        "requires_human_review": True,
                        "dependencies": ["AI-002"]
                    },
                    {
                        "id": "AI-004",
                        "assignee": "Jennifer Walsh",
                        "task": "Brief board chair on situation and preliminary findings",
                        "due_date": "2025-01-20",
                        "priority": "high",
                        "context": "I'll brief the board chair by end of day",
                        "confidence": "high",
                        "opus_notes": "CEO committed to same-day briefing. High confidence on timing.",
                        "requires_human_review": False,
                        "dependencies": []
                    },
                    {
                        "id": "AI-005",
                        "assignee": "Sarah Chen",
                        "task": "Initiate IT security audit focused on financial system access logs",
                        "due_date": "2025-01-22",
                        "priority": "high",
                        "context": "I can have my team do a security audit",
                        "confidence": "high",
                        "opus_notes": "Security audit should run parallel to financial audit. Focus on access patterns.",
                        "requires_human_review": False,
                        "dependencies": []
                    },
                    {
                        "id": "AI-006",
                        "assignee": "Robert Kim",
                        "task": "Secure and preserve all relevant financial records",
                        "due_date": "2025-01-20",
                        "priority": "high",
                        "context": "Someone needs to secure all relevant financial records",
                        "confidence": "high",
                        "opus_notes": "Immediate action required. This is implicit in Jennifer's priorities list.",
                        "requires_human_review": False,
                        "dependencies": []
                    },
                    {
                        "id": "AI-007",
                        "assignee": "Robert Kim",
                        "task": "Identify and engage forensic accounting firm",
                        "due_date": "2025-01-21",
                        "priority": "high",
                        "context": "We need outside forensic accountants",
                        "confidence": "high",
                        "opus_notes": "CFO office should lead vendor selection given financial nature.",
                        "requires_human_review": True,
                        "dependencies": []
                    },
                    {
                        "id": "AI-008",
                        "assignee": "Patricia Moore",
                        "task": "Compile list of employees with financial system access",
                        "due_date": "2025-01-21",
                        "priority": "high",
                        "context": "HR needs to review who had access to the systems",
                        "confidence": "high",
                        "opus_notes": "HR access review supports security audit.",
                        "requires_human_review": False,
                        "dependencies": []
                    }
                ],
                "metadata": {
                    "total_items": 8,
                    "escalation_resolved": True,
                    "human_review_needed": True,
                    "review_items": ["AI-001", "AI-002", "AI-003", "AI-007"]
                }
            },
            "reasoning": {
                "escalation_type": "high_stakes",
                "key_decisions": [
                    {
                        "decision": "Assigned Robert Kim as primary owner for audit-related items",
                        "rationale": "As CFO, he has authority and responsibility for financial matters",
                        "alternatives_considered": ["Creating joint ownership with legal", "Assigning to external party"]
                    },
                    {
                        "decision": "Added implicit action items from Jennifer's priority list",
                        "rationale": "CEO stated priorities but didn't explicitly assign; reasonable to infer CFO/HR ownership",
                        "alternatives_considered": ["Only extracting explicit assignments", "Flagging for human assignment"]
                    },
                    {
                        "decision": "Marked 4 items for human review",
                        "rationale": "Items involving legal liability, termination, or significant financial decisions",
                        "alternatives_considered": ["Marking all items for review", "Marking none given clear context"]
                    }
                ],
                "confidence_assessment": "High confidence in item identification, medium confidence in specific assignments due to meeting's rushed ending",
                "recommended_followups": [
                    "Confirm assignments in follow-up meeting between Jennifer, Robert, and David",
                    "Establish formal communication protocol for this matter",
                    "Document chain of custody for financial records"
                ]
            },
            "process_improvement": {
                "haiku_prompt_suggestion": "Add guidance for handling implicit assignments when leadership states priorities",
                "escalation_criteria_suggestion": "Current auto-escalate for legal/financial terms worked correctly"
            }
        }, indent=2)


class MockMessages:
    """Mock messages endpoint."""
    def __init__(self, client):
        self.client = client
    
    def create(self, **kwargs):
        return self.client.create(**kwargs)


def run_mock_test():
    """Run extraction test with mock API responses."""
    print("=" * 60)
    print("Meeting Action Item Extractor - Mock Test")
    print("=" * 60)
    print()
    
    # Import the orchestrator
    try:
        from orchestrator import ActionExtractorOrchestrator, ModelTier
    except ImportError:
        print("Error: Run this from the tests/ directory or project root")
        print("  cd meeting-action-extractor && python tests/test_extraction.py")
        sys.exit(1)
    
    # Create orchestrator with mock setup
    # Paths are relative to project root
    project_root = Path(__file__).parent.parent
    orchestrator = ActionExtractorOrchestrator(
        api_key="mock-key",
        prompts_dir=str(project_root / "prompts"),
        config_dir=str(project_root / "config")
    )
    
    # Replace client with mock
    mock_client = MockAnthropicClient()
    orchestrator.client = type('MockClient', (), {'messages': MockMessages(mock_client)})()
    
    # Test 1: Standard meeting transcript
    print("-" * 40)
    print("TEST 1: Standard Product Team Standup")
    print("-" * 40)
    
    result1 = orchestrator.extract_action_items(
        task_id="test-001",
        transcript=SAMPLE_TRANSCRIPT
    )
    
    print(f"\nResult Summary:")
    print(f"  Action items found: {len(result1.final_output.get('action_items', []))}")
    print(f"  Escalated: {result1.escalated}")
    print(f"  Stages: {[s.model.name for s in result1.stages]}")
    print(f"  Total cost: ${result1.total_cost:.6f}")
    
    print("\nExtracted Action Items:")
    for item in result1.final_output.get("action_items", []):
        print(f"  [{item['id']}] {item['assignee']}: {item['task'][:50]}...")
        print(f"           Due: {item.get('due_date', 'N/A')} | Priority: {item['priority']}")
    
    # Test 2: Complex meeting requiring escalation
    print("\n" + "-" * 40)
    print("TEST 2: Emergency Leadership Meeting (Should Escalate)")
    print("-" * 40)
    
    result2 = orchestrator.extract_action_items(
        task_id="test-002",
        transcript=COMPLEX_TRANSCRIPT
    )
    
    print(f"\nResult Summary:")
    print(f"  Action items found: {len(result2.final_output.get('action_items', []))}")
    print(f"  Escalated: {result2.escalated}")
    print(f"  Stages: {[s.model.name for s in result2.stages]}")
    print(f"  Total cost: ${result2.total_cost:.6f}")
    
    if result2.escalated:
        print("\n  ⚠️  Escalated to Opus due to high-stakes content")
        
        # Show items requiring human review
        review_items = result2.final_output.get("metadata", {}).get("review_items", [])
        if review_items:
            print(f"  Items flagged for human review: {review_items}")
    
    print("\nExtracted Action Items:")
    for item in result2.final_output.get("action_items", []):
        review_flag = "🔍" if item.get("requires_human_review") else "  "
        print(f"  {review_flag}[{item['id']}] {item['assignee']}: {item['task'][:45]}...")
        if item.get("opus_notes"):
            print(f"            Opus note: {item['opus_notes'][:50]}...")
    
    # Summary
    print("\n" + "=" * 60)
    print("Cost Summary")
    print("=" * 60)
    summary = orchestrator.get_cost_summary()
    print(f"  Total tasks processed: {summary['total_tasks']}")
    print(f"  Escalation rate: {summary['escalation_rate']}%")
    print(f"  Total cost: ${summary['total_cost']:.4f}")
    print(f"  Avg cost per task: ${summary['avg_cost_per_task']:.6f}")
    
    print("\n✅ Mock tests completed successfully!")
    return orchestrator


def run_real_test(api_key: str, transcript_path: Optional[str] = None):
    """Run extraction test with real API calls."""
    print("=" * 60)
    print("Meeting Action Item Extractor - Real API Test")
    print("=" * 60)
    print()
    
    from orchestrator import ActionExtractorOrchestrator
    
    # Load transcript
    if transcript_path:
        with open(transcript_path, 'r') as f:
            transcript = f.read()
        print(f"Loaded transcript from: {transcript_path}")
    else:
        transcript = SAMPLE_TRANSCRIPT
        print("Using sample transcript")
    
    print(f"Transcript length: {len(transcript)} chars")
    print()
    
    # Create orchestrator
    project_root = Path(__file__).parent.parent
    orchestrator = ActionExtractorOrchestrator(
        api_key=api_key,
        prompts_dir=str(project_root / "prompts"),
        config_dir=str(project_root / "config")
    )
    
    # Run extraction
    print("Starting extraction pipeline...")
    start_time = time.time()
    
    result = orchestrator.extract_action_items(
        task_id=f"real-test-{int(time.time())}",
        transcript=transcript
    )
    
    elapsed = time.time() - start_time
    
    # Display results
    print(f"\n{'=' * 60}")
    print("RESULTS")
    print("=" * 60)
    print(f"Time elapsed: {elapsed:.2f}s")
    print(f"Escalated: {result.escalated}")
    print(f"Stages used: {[s.model.name for s in result.stages]}")
    print(f"Total cost: ${result.total_cost:.6f}")
    
    print(f"\nAction Items ({len(result.final_output.get('action_items', []))}):")
    print("-" * 40)
    
    for item in result.final_output.get("action_items", []):
        print(f"\n[{item['id']}] {item['assignee']}")
        print(f"  Task: {item['task']}")
        print(f"  Due: {item.get('due_date', 'Not specified')}")
        print(f"  Priority: {item['priority']} | Confidence: {item['confidence']}")
    
    # Save results
    output_file = f"extraction_result_{int(time.time())}.json"
    with open(output_file, 'w') as f:
        json.dump({
            "task_id": result.task_id,
            "escalated": result.escalated,
            "total_cost": result.total_cost,
            "action_items": result.final_output.get("action_items", []),
            "metadata": result.final_output.get("metadata", {})
        }, f, indent=2)
    
    print(f"\n✅ Results saved to: {output_file}")
    
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Test the Meeting Action Item Extractor"
    )
    parser.add_argument(
        "--api-key",
        help="Anthropic API key for real API testing"
    )
    parser.add_argument(
        "--transcript",
        help="Path to custom transcript file"
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Force mock mode even with API key"
    )
    
    args = parser.parse_args()
    
    if args.api_key and not args.mock:
        run_real_test(args.api_key, args.transcript)
    else:
        run_mock_test()


if __name__ == "__main__":
    main()
