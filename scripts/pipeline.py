#!/usr/bin/env python3
"""
Clara Answers Automation Pipeline
Pipeline A: Demo transcript -> Account Memo JSON + Retell Agent Spec (v1)
Pipeline B: Onboarding transcript -> Updated Memo + Agent Spec (v2) + Changelog
"""

import os
import json
import re
import time
import logging
from pathlib import Path
from datetime import datetime
from google import genai
from google.genai import types

# ─── Configuration ────────────────────────────────────────────────────────────
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
BASE_DIR = Path(__file__).parent.parent
TRANSCRIPTS_DIR = BASE_DIR / "data" / "transcripts"
OUTPUTS_DIR = BASE_DIR / "outputs" / "accounts"
CHANGELOG_DIR = BASE_DIR / "changelog"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(BASE_DIR / "pipeline.log")
    ]
)
log = logging.getLogger(__name__)

# ─── Gemini Setup ─────────────────────────────────────────────────────────────
def get_gemini_model():
    if not GEMINI_API_KEY:
        raise EnvironmentError("GEMINI_API_KEY not set. Export it before running.")
    genai.configure(api_key=GEMINI_API_KEY)
 client = genai.Client(api_key=GEMINI_API_KEY)
return client

def call_gemini(model, prompt: str, retries: int = 3) -> str:
    for attempt in range(retries):
        try:
response = model.models.generate_content(
    model="gemini-2.0-flash",
    contents=prompt
)
return response.text
        except Exception as e:
            log.warning(f"Gemini attempt {attempt+1} failed: {e}")
            time.sleep(2 ** attempt)
    raise RuntimeError("Gemini failed after retries")

# ─── Prompts ──────────────────────────────────────────────────────────────────
EXTRACTION_PROMPT_TEMPLATE = """
You are a configuration assistant for Clara Answers, an AI voice agent for service trade businesses.

Extract structured data from this transcript and return ONLY a valid JSON object.
Do NOT invent information. If a field is unknown, use null.
Collect questions about genuinely missing info in "questions_or_unknowns".

Required JSON schema:
{{
  "account_id": "<provided>",
  "company_name": "<string>",
  "business_hours": {{
    "days": "<string e.g. Monday-Friday>",
    "start": "<HH:MM>",
    "end": "<HH:MM>",
    "timezone": "<e.g. America/Chicago>",
    "notes": "<string or null>"
  }},
  "office_address": "<string or null>",
  "services_supported": ["<list of services>"],
  "emergency_definition": ["<list of emergency triggers>"],
  "emergency_routing_rules": {{
    "primary": {{
      "name": "<name or null>",
      "phone": "<phone or null>",
      "timeout_seconds": <number or null>
    }},
    "secondary": {{
      "name": "<name or null>",
      "phone": "<phone or null>",
      "timeout_seconds": <number or null>
    }},
    "fallback_message": "<what to say if all transfers fail or null>"
  }},
  "non_emergency_routing_rules": {{
    "action": "<collect_details | schedule | voicemail>",
    "notes": "<string or null>"
  }},
  "call_transfer_rules": {{
    "timeout_seconds": <number or null>,
    "retry_count": <number or null>,
    "fail_message": "<string or null>"
  }},
  "integration_constraints": ["<list of constraints or empty list>"],
  "after_hours_flow_summary": "<2-3 sentence summary or null>",
  "office_hours_flow_summary": "<2-3 sentence summary or null>",
  "special_instructions": ["<list or empty>"],
  "questions_or_unknowns": ["<only truly missing critical info>"],
  "notes": "<short freeform notes or null>"
}}

Account ID: {account_id}

Transcript:
{transcript}

Return ONLY the JSON. No explanation, no markdown fences.
"""

UPDATE_PROMPT_TEMPLATE = """
You are updating an existing Clara Answers agent configuration based on an onboarding call.

Existing account memo (v1):
{existing_memo}

Onboarding transcript:
{transcript}

Instructions:
1. Apply ONLY the changes explicitly stated in the onboarding transcript.
2. Do NOT change fields not mentioned.
3. Return the complete updated JSON (same schema as v1).
4. Also return a separate "changes" array listing each change made.

Return ONLY a valid JSON object in this format:
{{
  "updated_memo": {{ ...full updated account memo... }},
  "changes": [
    {{
      "field": "<field path e.g. emergency_routing_rules.primary.timeout_seconds>",
      "old_value": "<what it was>",
      "new_value": "<what it is now>",
      "reason": "<brief reason from transcript>"
    }}
  ]
}}

No markdown fences. No explanation. Only JSON.
"""

PROMPT_GENERATION_TEMPLATE = """
You are generating a system prompt for Clara, an AI voice agent for {company_name}.

Use the following configuration to generate a natural, professional voice agent prompt.

Configuration:
{config_json}

Requirements for the generated prompt:
1. Clara must identify herself as "Clara from {company_name}" at the start.
2. Business hours flow must include:
   - Greeting
   - Ask purpose of call
   - Collect caller name and callback number
   - Route or transfer to correct department
   - Fallback if transfer fails
   - Ask if they need anything else
   - Close the call
3. After-hours flow must include:
   - Greeting + state office is closed
   - Ask purpose of call
   - Confirm if emergency (use company's definition)
   - If emergency: immediately collect name, number, address, then attempt transfer
   - If transfer fails: use the exact fallback message configured
   - If non-emergency: collect details, confirm follow-up during business hours
   - Ask if anything else needed
   - Close
4. Never ask for credit card info unless explicitly allowed.
5. Never mention "function calls", "tools", or internal systems to caller.
6. Sound warm and professional, not robotic.
7. Do not ask unnecessary questions.
{special_rules}

Generate the full system prompt for this agent. Be thorough but natural.
Return ONLY the system prompt text. No JSON, no explanation.
"""

# ─── Core Functions ───────────────────────────────────────────────────────────

def extract_json_safe(text: str) -> dict:
    """Safely extract JSON from LLM response, stripping markdown fences if present."""
    text = text.strip()
    # Remove markdown code fences if present
    text = re.sub(r'^```(?:json)?\n?', '', text)
    text = re.sub(r'\n?```$', '', text)
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        log.error(f"JSON parse error: {e}")
        log.debug(f"Raw text: {text[:500]}")
        raise

def save_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    log.info(f"Saved: {path}")

def load_json(path: Path) -> dict:
    with open(path) as f:
        return json.load(f)

def read_transcript(path: Path) -> str:
    with open(path) as f:
        return f.read()

def build_agent_spec(account_id: str, memo: dict, system_prompt: str, version: str) -> dict:
    """Build the Retell Agent Draft Spec JSON."""
    bh = memo.get("business_hours", {})
    er = memo.get("emergency_routing_rules", {})
    
    return {
        "agent_name": f"Clara - {memo.get('company_name', account_id)}",
        "version": version,
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "voice_style": {
            "tone": "warm, professional, calm",
            "language": "en-US",
            "multilingual_note": next(
                (s for s in memo.get("special_instructions", []) if "spanish" in s.lower()),
                None
            )
        },
        "system_prompt": system_prompt,
        "key_variables": {
            "timezone": bh.get("timezone"),
            "business_hours_start": bh.get("start"),
            "business_hours_end": bh.get("end"),
            "business_days": bh.get("days"),
            "company_address": memo.get("office_address"),
            "emergency_primary_phone": er.get("primary", {}).get("phone"),
            "emergency_secondary_phone": er.get("secondary", {}).get("phone"),
            "transfer_timeout_seconds": memo.get("call_transfer_rules", {}).get("timeout_seconds")
        },
        "tool_invocation_placeholders": {
            "note": "Tools are invoked silently. Never mention tools, APIs, or transfers to the caller by name.",
            "transfer_call": "Used when routing to emergency contacts",
            "create_service_job": "Used for non-emergency scheduling (if integration allowed)"
        },
        "call_transfer_protocol": {
            "primary_contact": er.get("primary"),
            "secondary_contact": er.get("secondary"),
            "timeout_seconds": memo.get("call_transfer_rules", {}).get("timeout_seconds"),
            "fail_action": er.get("fallback_message")
        },
        "fallback_protocol": {
            "message": er.get("fallback_message"),
            "assurance": "Caller is told team has been notified and will follow up promptly."
        },
        "integration_constraints": memo.get("integration_constraints", [])
    }

# ─── Pipeline A: Demo -> v1 ───────────────────────────────────────────────────

def run_pipeline_a(account_id: str, transcript_path: Path, model) -> dict:
    log.info(f"=== Pipeline A: {account_id} ===")
    
    transcript = read_transcript(transcript_path)
    
    # Step 1: Extract account memo
    log.info(f"[{account_id}] Extracting account memo via Gemini...")
    extraction_prompt = EXTRACTION_PROMPT_TEMPLATE.format(
        account_id=account_id,
        transcript=transcript
    )
    raw = call_gemini(model, extraction_prompt)
    memo = extract_json_safe(raw)
    memo["account_id"] = account_id
    memo["pipeline_version"] = "v1"
    memo["created_at"] = datetime.utcnow().isoformat() + "Z"
    
    # Step 2: Generate agent prompt
    log.info(f"[{account_id}] Generating agent system prompt...")
    special_rules = ""
    if memo.get("special_instructions"):
        special_rules = "Additional special rules:\n" + "\n".join(
            f"- {s}" for s in memo["special_instructions"]
        )
    
    prompt_gen = PROMPT_GENERATION_TEMPLATE.format(
        company_name=memo.get("company_name", account_id),
        config_json=json.dumps(memo, indent=2),
        special_rules=special_rules
    )
    system_prompt = call_gemini(model, prompt_gen)
    
    # Step 3: Build agent spec
    agent_spec = build_agent_spec(account_id, memo, system_prompt, "v1")
    
    # Step 4: Save outputs
    out_dir = OUTPUTS_DIR / account_id / "v1"
    save_json(out_dir / "account_memo.json", memo)
    save_json(out_dir / "agent_spec.json", agent_spec)
    
    log.info(f"[{account_id}] Pipeline A complete. Outputs in {out_dir}")
    return {"memo": memo, "agent_spec": agent_spec}

# ─── Pipeline B: Onboarding -> v2 ────────────────────────────────────────────

def run_pipeline_b(account_id: str, transcript_path: Path, model) -> dict:
    log.info(f"=== Pipeline B: {account_id} ===")
    
    # Load existing v1
    v1_memo_path = OUTPUTS_DIR / account_id / "v1" / "account_memo.json"
    if not v1_memo_path.exists():
        raise FileNotFoundError(f"v1 memo not found for {account_id}. Run Pipeline A first.")
    
    existing_memo = load_json(v1_memo_path)
    transcript = read_transcript(transcript_path)
    
    # Step 1: Extract updates
    log.info(f"[{account_id}] Applying onboarding updates via Gemini...")
    update_prompt = UPDATE_PROMPT_TEMPLATE.format(
        existing_memo=json.dumps(existing_memo, indent=2),
        transcript=transcript
    )
    raw = call_gemini(model, update_prompt)
    result = extract_json_safe(raw)
    
    updated_memo = result["updated_memo"]
    changes = result.get("changes", [])
    
    updated_memo["account_id"] = account_id
    updated_memo["pipeline_version"] = "v2"
    updated_memo["updated_at"] = datetime.utcnow().isoformat() + "Z"
    
    # Step 2: Regenerate agent prompt
    log.info(f"[{account_id}] Regenerating agent system prompt for v2...")
    special_rules = ""
    if updated_memo.get("special_instructions"):
        special_rules = "Additional special rules:\n" + "\n".join(
            f"- {s}" for s in updated_memo["special_instructions"]
        )
    
    prompt_gen = PROMPT_GENERATION_TEMPLATE.format(
        company_name=updated_memo.get("company_name", account_id),
        config_json=json.dumps(updated_memo, indent=2),
        special_rules=special_rules
    )
    system_prompt = call_gemini(model, prompt_gen)
    
    # Step 3: Build v2 agent spec
    agent_spec_v2 = build_agent_spec(account_id, updated_memo, system_prompt, "v2")
    
    # Step 4: Build changelog
    changelog = {
        "account_id": account_id,
        "company_name": updated_memo.get("company_name"),
        "changelog_generated_at": datetime.utcnow().isoformat() + "Z",
        "v1_created_at": existing_memo.get("created_at"),
        "v2_created_at": updated_memo.get("updated_at"),
        "changes": changes,
        "summary": f"{len(changes)} field(s) updated during onboarding."
    }
    
    # Step 5: Save outputs
    out_dir = OUTPUTS_DIR / account_id / "v2"
    save_json(out_dir / "account_memo.json", updated_memo)
    save_json(out_dir / "agent_spec.json", agent_spec_v2)
    
    changelog_path = CHANGELOG_DIR / f"changelog_{account_id}.json"
    save_json(changelog_path, changelog)
    
    # Also save a human-readable markdown changelog
    md_lines = [
        f"# Changelog: {updated_memo.get('company_name', account_id)}",
        f"**Account ID:** {account_id}",
        f"**v1 created:** {existing_memo.get('created_at', 'unknown')}",
        f"**v2 created:** {updated_memo.get('updated_at')}",
        f"\n## Changes ({len(changes)} total)\n"
    ]
    for c in changes:
        md_lines.append(f"### `{c.get('field')}`")
        md_lines.append(f"- **Old:** `{c.get('old_value')}`")
        md_lines.append(f"- **New:** `{c.get('new_value')}`")
        md_lines.append(f"- **Reason:** {c.get('reason')}\n")
    
    changelog_md = CHANGELOG_DIR / f"changelog_{account_id}.md"
    changelog_md.parent.mkdir(parents=True, exist_ok=True)
    changelog_md.write_text("\n".join(md_lines))
    
    log.info(f"[{account_id}] Pipeline B complete. {len(changes)} changes applied.")
    return {"memo": updated_memo, "agent_spec": agent_spec_v2, "changelog": changelog}

# ─── Batch Runner ─────────────────────────────────────────────────────────────

def run_batch():
    """Run Pipeline A then B for all accounts found in transcripts dir."""
    if not GEMINI_API_KEY:
        log.error("GEMINI_API_KEY not set. Please export it.")
        return
    
    model = get_gemini_model()
    results = {"pipeline_a": {}, "pipeline_b": {}, "errors": []}
    
    # Discover accounts from demo transcripts
    demo_files = sorted(TRANSCRIPTS_DIR.glob("demo_ACT*.txt"))
    account_ids = [f.stem.replace("demo_", "") for f in demo_files]
    
    log.info(f"Found {len(account_ids)} accounts: {account_ids}")
    
    # Pipeline A for all
    for account_id in account_ids:
        transcript_path = TRANSCRIPTS_DIR / f"demo_{account_id}.txt"
        try:
            results["pipeline_a"][account_id] = "success"
            run_pipeline_a(account_id, transcript_path, model)
            time.sleep(1)  # Rate limit buffer
        except Exception as e:
            log.error(f"Pipeline A failed for {account_id}: {e}")
            results["pipeline_a"][account_id] = f"error: {e}"
            results["errors"].append({"account": account_id, "pipeline": "A", "error": str(e)})
    
    # Pipeline B for all — handle split file (ACT003-005 in one file)
    for account_id in account_ids:
        onboarding_path = TRANSCRIPTS_DIR / f"onboarding_{account_id}.txt"
        combined_path = TRANSCRIPTS_DIR / "onboarding_ACT003_005.txt"
        
        # For ACT003-005, extract relevant section from combined file
        if not onboarding_path.exists() and combined_path.exists():
            full = combined_path.read_text()
            # Find the section for this account
            marker = f"Account ACT{account_id[-3:]}"
            sections = full.split("---")
            matched = next((s for s in sections if account_id in s), None)
            if matched:
                onboarding_path = TRANSCRIPTS_DIR / f"onboarding_{account_id}_extracted.txt"
                onboarding_path.write_text(matched.strip())
        
        if not onboarding_path.exists():
            log.warning(f"No onboarding transcript found for {account_id}, skipping Pipeline B")
            results["pipeline_b"][account_id] = "skipped: no transcript"
            continue
        
        try:
            results["pipeline_b"][account_id] = "success"
            run_pipeline_b(account_id, onboarding_path, model)
            time.sleep(1)
        except Exception as e:
            log.error(f"Pipeline B failed for {account_id}: {e}")
            results["pipeline_b"][account_id] = f"error: {e}"
            results["errors"].append({"account": account_id, "pipeline": "B", "error": str(e)})
    
    # Summary
    summary_path = BASE_DIR / "outputs" / "run_summary.json"
    summary = {
        "run_at": datetime.utcnow().isoformat() + "Z",
        "accounts_processed": len(account_ids),
        "results": results
    }
    save_json(summary_path, summary)
    
    log.info("=== Batch complete ===")
    log.info(f"Summary saved to {summary_path}")
    print("\n" + "="*50)
    print(f"✅ Processed {len(account_ids)} accounts")
    print(f"Pipeline A: {sum(1 for v in results['pipeline_a'].values() if v == 'success')} success")
    print(f"Pipeline B: {sum(1 for v in results['pipeline_b'].values() if v == 'success')} success")
    if results["errors"]:
        print(f"❌ {len(results['errors'])} errors — check pipeline.log")
    print("="*50)

if __name__ == "__main__":
    run_batch()
