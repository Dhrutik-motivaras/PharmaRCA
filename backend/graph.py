import os
import re
import time
import json
from typing import TypedDict, Any, List, Optional, Dict
from dotenv import load_dotenv

from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, END

# Load environment variables
load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL")

# Fail fast at startup if required environment variables are missing
if not GROQ_API_KEY:
    raise ValueError(
        "Missing required environment variable: GROQ_API_KEY. "
        "Please specify GROQ_API_KEY in your .env file."
    )

if not GROQ_MODEL:
    raise ValueError(
        "Missing required environment variable: GROQ_MODEL. "
        "Please specify GROQ_MODEL in your .env file."
    )

# Log the model in use at startup (never log the API key)
print(f"Using Groq model: {GROQ_MODEL}")

# System prompt enforcing strict pharmaceutical GMP truthfulness
SYSTEM_PROMPT = (
    "You are a pharmaceutical GMP quality expert supporting API manufacturing investigations. "
    "Use ONLY facts directly stated in the provided text. Never invent data or assume details "
    "(such as batch numbers, equipment tags, limits, or dates). "
    "If the input text has too little information, return mostly null or empty fields and multiple missing_evidence items. "
    "Never invent facts. Return valid JSON only."
)

# LLM with JSON mode (works for most Groq-hosted models)
llm = ChatGroq(
    model=GROQ_MODEL,
    temperature=0.1,
    model_kwargs={"response_format": {"type": "json_object"}},
    groq_api_key=GROQ_API_KEY
)

# Fallback LLM without JSON mode (for reasoning/thinking models that reject response_format)
llm_no_json = ChatGroq(
    model=GROQ_MODEL,
    temperature=0.1,
    groq_api_key=GROQ_API_KEY
)


def _extract_retry_seconds(error_msg: str, max_wait: int = 30) -> int:
    """Parse 'try again in Xs' from a Groq 429 error message. Default 5 s."""
    m = re.search(r'try again in (\d+(?:\.\d+)?)s', error_msg, re.IGNORECASE)
    if m:
        return min(int(float(m.group(1))) + 1, max_wait)
    return 5


def _parse_json_content(content: str) -> dict:
    """
    Strip markdown fences, then try json.loads.
    If that fails, extract the substring between the first '{' and last '}'
    (handles reasoning models that prepend text before the JSON object).
    """
    text = content.strip()

    # Strip ```json ... ``` or ``` ... ``` fences
    if text.startswith("```json"):
        text = text[7:]
    if text.startswith("```"):
        text = text[3:]
    if text.endswith("```"):
        text = text[:-3]
    text = text.strip()

    # First attempt: direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Second attempt: extract first '{' … last '}' (handles leading reasoning text)
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError as e:
            raise RuntimeError(
                f"Failed to parse Groq response as JSON: {e}. Response was: {content}"
            ) from e

    raise RuntimeError(
        f"No JSON object found in Groq response. Response was: {content}"
    )


def _invoke_with_retry(messages: list) -> str:
    """
    Call the LLM (with JSON mode first, fallback without) with one 429 retry.
    Returns the raw content string.
    Raises RuntimeError tagged '__RATE_LIMITED__' on persistent 429.
    Raises RuntimeError on other failures.
    """
    use_json_mode = True  # start optimistically

    for attempt in range(2):  # up to 2 attempts (retry once after 429)
        active_llm = llm if use_json_mode else llm_no_json
        try:
            response = active_llm.invoke(messages)
            return response.content
        except Exception as e:
            err = str(e)

            # --- 429 rate-limit: wait then retry once ---
            if "429" in err or "rate_limit" in err.lower():
                if attempt == 0:
                    wait = _extract_retry_seconds(err)
                    print(f"[graph] Groq 429 rate limit — waiting {wait}s before retry...")
                    time.sleep(wait)
                    continue  # retry the same attempt block
                # Second 429 → surface as special marker for main.py
                raise RuntimeError(f"__RATE_LIMITED__: {err}") from e

            # --- JSON mode rejected (some reasoning models) → switch off and retry ---
            json_mode_errors = ("response_format", "json_object", "unsupported", "400")
            if use_json_mode and any(kw in err.lower() for kw in json_mode_errors):
                if attempt == 0:
                    print(f"[graph] JSON mode not supported by {GROQ_MODEL} — retrying without response_format.")
                    use_json_mode = False
                    continue  # retry with llm_no_json
            
            # All other errors
            raise RuntimeError(f"Groq API call failed: {err}") from e

    # Should not be reached
    raise RuntimeError("Groq API call failed: unexpected exit from retry loop.")


def ask(prompt: str) -> dict:
    """
    Calls the LLM with the standard system prompt and parses the JSON response.

    - Tries JSON mode first; automatically falls back to plain mode for models
      that do not support response_format (e.g. reasoning/thinking models).
    - Retries once after a 429 rate-limit response, waiting up to 30 s.
    - Raises RuntimeError('__RATE_LIMITED__: ...') on a persistent 429 so that
      /api/analyze can return HTTP 429 with a user-friendly message.
    - Raises RuntimeError on other LLM or JSON-parse failures (→ HTTP 502).
    """
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=prompt),
    ]
    content = _invoke_with_retry(messages)
    return _parse_json_content(content)


# State schema for the LangGraph workflow
class RCAState(TypedDict, total=False):
    source_text: str
    form: Dict[str, Any]
    five_whys: List[Dict[str, Any]]
    fishbone: Dict[str, List[str]]
    root_causes: List[Dict[str, Any]]
    contributing_factors: List[str]
    missing_evidence: List[Dict[str, Any]]
    capa: List[Dict[str, Any]]


# Node 1: Extract basic deviation information
def extract_node(state: RCAState) -> dict:
    text = state.get("source_text", "")
    prompt = f"""Extract deviation details from the following manufacturing record text.
Return a single JSON object with these exact keys:
- "title": if the text has no title, write a short factual title (max 10 words), e.g. "Impurity B above limit in Batch API-2418". Never return null.
- "batch_number": batch/lot number if explicitly stated in text, else null. Never invent.
- "product_name": only the API/product name if the text states it. If only an intermediate or raw material is mentioned, return null. Never invent.
- "process_stage": stage/step of synthesis/crystallization/isolation if stated, else null. Never invent.
- "equipment": equipment tag/ID/name if stated, else null. Never invent.
- "date_of_occurrence": date/time mentioned if stated, else null. Never invent.
- "severity": at least "Major" if a specification/assay/impurity limit failed, a process limit was exceeded, or a wrong material was processed. "Critical" only if the text indicates patient impact or the product was already released. "Minor" only if no specification failed. Return null if unclear or if the text has too little information.
- "description": factual summary of the deviation or null. Never invent.
- "immediate_action": initial containment or action taken if stated, else null. Never invent.

Rules:
- If the input text has too little information, return mostly null/empty fields. Never invent facts, numbers, batch numbers, or equipment.

Source Text:
{text}
"""
    result = ask(prompt)
    if not isinstance(result, dict):
        result = {}
    # Guarantee title is never null
    if not result.get("title"):
        result["title"] = "Deviation Investigation Record"
    return {"form": result}


# Node 2: Perform 5 Whys analysis
def five_whys_node(state: RCAState) -> dict:
    text = state.get("source_text", "")
    prompt = f"""Perform a 5 Whys analysis based ONLY on the provided text.
Stop at the last level the text supports. Never add a level whose answer is "No direct evidence"; unknowns belong in missing evidence.
If the text has too little information to support why questions, return an empty list []. Never invent facts or answers.
Evidence MUST be an exact fact stated in the text.

Return a JSON object with a key "five_whys" containing a list of objects with:
- "why": number (1, 2, 3...)
- "question": string
- "answer": string (never "No direct evidence")
- "evidence": string (fact directly from text)

Source Text:
{text}
"""
    result = ask(prompt)
    five_whys = result.get("five_whys", []) if isinstance(result, dict) else []
    # Guarantee no five_whys item has answer equal to "No direct evidence"
    filtered_whys = []
    for item in five_whys:
        if isinstance(item, dict):
            ans = str(item.get("answer", "")).strip()
            if ans.lower() == "no direct evidence":
                continue
            filtered_whys.append(item)
    return {"five_whys": filtered_whys}


# Node 3: Fishbone (Ishikawa 6M) analysis
def fishbone_node(state: RCAState) -> dict:
    text = state.get("source_text", "")
    prompt = f"""Perform an Ishikawa / Fishbone 6M analysis based ONLY on the provided text.
Categorize potential causes under: man, machine, material, method, measurement, environment.

Rules:
- Every cause must be directly supported by a fact in the text, or be written as a hypothesis starting with "Possible:".
- Never put the same cause in two categories.
- Never state actions, omissions, or errors by people as facts unless the text says so.
- Never list effects or test results (e.g. out-of-spec assay, failed test, high impurity) as causes.
- Leave a category as [] when the text gives no basis for it.
- If the text has too little information, leave categories as empty lists []. Never invent causes.

Return a JSON object with key "fishbone" containing:
- "man": list of short potential causes
- "machine": list of short potential causes
- "material": list of short potential causes
- "method": list of short potential causes
- "measurement": list of short potential causes
- "environment": list of short potential causes

Source Text:
{text}
"""
    result = ask(prompt)
    fishbone = result.get("fishbone", result) if isinstance(result, dict) else {}
    seen_causes = set()
    cleaned_fishbone = {}
    for key in ["man", "machine", "material", "method", "measurement", "environment"]:
        causes = fishbone.get(key, [])
        cleaned_list = []
        if isinstance(causes, list):
            for c in causes:
                c_str = str(c).strip()
                if c_str and c_str.lower() not in seen_causes:
                    seen_causes.add(c_str.lower())
                    cleaned_list.append(c_str)
        cleaned_fishbone[key] = cleaned_list
    return {"fishbone": cleaned_fishbone}


# Node 4: Identify root causes and contributing factors
def root_causes_node(state: RCAState) -> dict:
    text = state.get("source_text", "")
    five_whys_str = json.dumps(state.get("five_whys", []))
    fishbone_str = json.dumps(state.get("fishbone", {}))

    prompt = f"""Identify confirmed or probable root causes and contributing factors from the text and findings.

Rules:
- List EVERY distinct cause as its own entry with a unique id ("rc1", "rc2", "rc3", etc.), including unconfirmed hypotheses written as "Possible: ...".
- Do not stop at the direct finding; if the text supports only the direct cause (e.g. a parameter was out of range), add the unknown "why" as an unconfirmed cause starting with "Possible:".
- "category" MUST be EXACTLY one of: "Man", "Machine", "Material", "Method", "Measurement", "Environment" (map process parameters or procedures to Method; never "Process", "Equipment", etc.).
- Anything the text states as a fact about a gap (e.g. material released on CoA only, controller calibration overdue by 14 months, operator trained on outdated SOP) MUST be a root cause with evidence_status = "supported", not just a contributing factor.
- evidence_status = "supported" ONLY when the text directly states the fact; hypotheses must be "unconfirmed".
- If the input text has too little information, return unconfirmed hypotheses ("Possible: ...") with evidence_status "unconfirmed". Never invent facts.

Return a JSON object with:
1. "root_causes": list of objects with:
   - "id": string ("rc1", "rc2", ...)
   - "description": string (start with "Possible:" if unconfirmed hypothesis)
   - "category": exactly one of "Man", "Machine", "Material", "Method", "Measurement", "Environment"
   - "confidence": "High", "Medium", or "Low"
   - "evidence_status": "supported" ONLY if directly stated in text, else "unconfirmed"
   - "supporting_evidence": string from text (or rationale if unconfirmed)
2. "contributing_factors": list of strings (or short descriptions)

Context:
Source Text: {text}
5 Whys: {five_whys_str}
Fishbone: {fishbone_str}
"""
    result = ask(prompt)
    root_causes = result.get("root_causes", []) if isinstance(result, dict) else []

    CATEGORY_MAP = {
        "man": "Man",
        "human": "Man",
        "personnel": "Man",
        "operator": "Man",
        "machine": "Machine",
        "equipment": "Machine",
        "material": "Material",
        "materials": "Material",
        "raw material": "Material",
        "method": "Method",
        "process": "Method",
        "procedure": "Method",
        "sop": "Method",
        "measurement": "Measurement",
        "analytical": "Measurement",
        "testing": "Measurement",
        "inspection": "Measurement",
        "environment": "Environment",
        "facility": "Environment"
    }
    VALID_6M = {"Man", "Machine", "Material", "Method", "Measurement", "Environment"}

    # Ensure every root cause has an id, valid 6M category, and valid evidence_status
    for idx, rc in enumerate(root_causes, 1):
        if isinstance(rc, dict):
            if "id" not in rc or not rc["id"]:
                rc["id"] = f"rc{idx}"
            cat_raw = str(rc.get("category", "")).strip()
            cat_norm = CATEGORY_MAP.get(cat_raw.lower(), cat_raw.capitalize())
            if cat_norm not in VALID_6M:
                cat_norm = "Method"
            rc["category"] = cat_norm

            if rc.get("evidence_status") not in ["supported", "unconfirmed"]:
                rc["evidence_status"] = "unconfirmed"

    contributing_factors = result.get("contributing_factors", []) if isinstance(result, dict) else []

    # If the text has too little info or no causes were extracted, provide at least one unconfirmed hypothesis
    if not root_causes:
        root_causes = [{
            "id": "rc1",
            "description": "Possible: Unspecified product test failure requiring full manufacturing and laboratory investigation",
            "category": "Method",
            "confidence": "Low",
            "evidence_status": "unconfirmed",
            "supporting_evidence": "Product failed a test (specific failure mode unknown in report)"
        }]

    return {
        "root_causes": root_causes,
        "contributing_factors": contributing_factors
    }


# Node 5: Missing evidence identification
def missing_evidence_node(state: RCAState) -> dict:
    text = state.get("source_text", "")
    root_causes = state.get("root_causes", [])
    root_causes_str = json.dumps(root_causes)

    existing_rc_ids = [rc["id"] for rc in root_causes if isinstance(rc, dict) and "id" in rc]
    valid_ids_str = ", ".join(f'"{i}"' for i in existing_rc_ids) if existing_rc_ids else '"rc1"'

    prompt = f"""Identify missing evidence or unverified GMP records needed to substantiate root causes.
Examples: batch records, equipment logs, calibration records, training records, SOP versions, operator interviews, retest results, raw material COA/testing, etc.

Rules:
- Return a maximum of 8 items, ordered by priority (highest priority investigation gaps first).
- Every "related_cause" MUST be the exact id of an existing root cause ({valid_ids_str}). Never invent or use a non-existent id.
- If the input text has too little information (e.g. vague or brief report), return prioritized missing_evidence items covering all unknown investigation facts.

Return a JSON object with a key "missing_evidence" containing a list of objects with:
- "item": string (name of record/evidence)
- "reason": string (why it is needed)
- "related_cause": string (must be one of: {valid_ids_str})

Context:
Source Text: {text}
Root Causes: {root_causes_str}
"""
    result = ask(prompt)
    missing_evidence = result.get("missing_evidence", []) if isinstance(result, dict) else []

    # Enforce max 8 items and valid related_cause IDs
    cleaned_evidence = []
    default_rc_id = existing_rc_ids[0] if existing_rc_ids else "rc1"
    for item in missing_evidence[:8]:
        if isinstance(item, dict):
            rel_cause = str(item.get("related_cause", "")).strip()
            if rel_cause not in existing_rc_ids:
                item["related_cause"] = default_rc_id
            cleaned_evidence.append(item)

    # For vague/brief reports with insufficient data, ensure critical GMP gaps are provided
    if len(cleaned_evidence) < 3 and len(text.strip()) < 120:
        default_items = [
            {"item": "Analytical test results and Certificate of Analysis (CoA)", "reason": "Identify exact test failed, parameter value, and acceptance limits", "related_cause": default_rc_id},
            {"item": "Batch Manufacturing Record (BMR)", "reason": "Verify equipment used, process parameters, execution logs, and material lot numbers", "related_cause": default_rc_id},
            {"item": "Equipment calibration records and maintenance logs", "reason": "Determine if equipment drift, malfunction, or out-of-calibration status contributed", "related_cause": default_rc_id},
            {"item": "Laboratory Investigation Report (LIR)", "reason": "Rule out analytical testing, sample preparation, or instrumentation error", "related_cause": default_rc_id}
        ]
        for def_item in default_items:
            if len(cleaned_evidence) < 8:
                cleaned_evidence.append(def_item)

    return {"missing_evidence": cleaned_evidence}


# Node 6: CAPA (Corrective and Preventive Actions)
def capa_node(state: RCAState) -> dict:
    text = state.get("source_text", "")
    root_causes = state.get("root_causes", [])
    root_causes_str = json.dumps(root_causes)

    existing_rc_ids = [rc["id"] for rc in root_causes if isinstance(rc, dict) and "id" in rc]
    valid_ids_str = ", ".join(f'"{i}"' for i in existing_rc_ids) if existing_rc_ids else '"rc1"'
    default_rc_id = existing_rc_ids[0] if existing_rc_ids else "rc1"

    prompt = f"""Propose Corrective and Preventive Actions (CAPA) directly linked to the identified root causes.

Rules:
- Provide at least one action for EVERY root cause in the list, including unconfirmed ones.
- For unconfirmed root causes, mark the explanation as "Pending confirmation of root cause: [explanation]".
- Each CAPA item MUST include "linked_root_cause" holding the exact id of the root cause it addresses ({valid_ids_str}). Never use a non-existent id.
- Each CAPA item MUST include a "status" field defaulting to "Proposed".
- Do NOT propose reprocessing, re-crystallization, rework, or retesting the batch as a CAPA; batch disposition is a QA decision, not a CAPA. Propose system, procedure, maintenance, calibration, or training actions instead.

Return a JSON object with a key "capa" containing a list of objects with:
- "type": "Corrective" or "Preventive"
- "action": string (clear, actionable step addressing root cause systemically; do NOT mention reprocessing or rework)
- "explanation": string (1-2 sentences; include "Pending confirmation of root cause" if root cause is unconfirmed)
- "linked_root_cause": string (must be one of: {valid_ids_str})
- "status": "Proposed"
- "suggested_owner": string (e.g. Production Lead, QA Manager, Maintenance, Engineering)
- "target_days": integer (suggested timeline in days, e.g. 15, 30, 60)

Context:
Source Text: {text}
Root Causes: {root_causes_str}
"""
    result = ask(prompt)
    capa = result.get("capa", []) if isinstance(result, dict) else []

    disallowed_keywords = ["reprocess", "re-process", "rework", "re-crystalliz", "recrystalliz", "retesting the batch", "re-test the batch"]

    cleaned_capa = []
    covered_rc_ids = set()

    # Map of root causes for quick lookup
    rc_map = {rc.get("id"): rc for rc in root_causes if isinstance(rc, dict)}

    for item in capa:
        if isinstance(item, dict):
            # Enforce status
            if "status" not in item or not item["status"]:
                item["status"] = "Proposed"

            # Enforce valid linked_root_cause
            rc_id = str(item.get("linked_root_cause", "")).strip()
            if rc_id not in existing_rc_ids:
                rc_id = default_rc_id
            item["linked_root_cause"] = rc_id
            covered_rc_ids.add(rc_id)

            # Scrub any accidental mention of reprocess/rework/re-crystallize
            action_text = item.get("action", "")
            action_lower = action_text.lower()
            if any(kw in action_lower for kw in disallowed_keywords):
                target_rc = rc_map.get(rc_id, {})
                desc = target_rc.get("description", "identified root cause")
                item["action"] = f"Review and revise standard operating procedures and preventive controls for {desc}"

            # Check explanation for unconfirmed causes
            target_rc = rc_map.get(rc_id, {})
            if target_rc.get("evidence_status") == "unconfirmed":
                exp = item.get("explanation", "")
                if "pending confirmation" not in exp.lower():
                    item["explanation"] = f"Pending confirmation of root cause: {exp}"

            cleaned_capa.append(item)

    # Ensure at least one action per root cause
    for rc in root_causes:
        if isinstance(rc, dict):
            rc_id = rc.get("id")
            if rc_id and rc_id not in covered_rc_ids:
                is_unconf = rc.get("evidence_status") == "unconfirmed"
                explanation = "Pending confirmation of root cause" if is_unconf else "Action to eliminate confirmed root cause"
                desc = rc.get("description", "")
                cleaned_capa.append({
                    "type": "Preventive" if is_unconf else "Corrective",
                    "action": f"Implement preventive maintenance and procedural controls regarding {desc}",
                    "explanation": explanation,
                    "linked_root_cause": rc_id,
                    "status": "Proposed",
                    "suggested_owner": "Quality Assurance",
                    "target_days": 30
                })
                covered_rc_ids.add(rc_id)

    return {"capa": cleaned_capa}


# Build LangGraph workflow
workflow = StateGraph(RCAState)

# Add nodes
workflow.add_node("extract", extract_node)
workflow.add_node("five_whys", five_whys_node)
workflow.add_node("fishbone", fishbone_node)
workflow.add_node("root_causes", root_causes_node)
workflow.add_node("missing_evidence", missing_evidence_node)
workflow.add_node("capa", capa_node)

# Set edges: extract -> five_whys -> fishbone -> root_causes -> missing_evidence -> capa -> END
workflow.set_entry_point("extract")
workflow.add_edge("extract", "five_whys")
workflow.add_edge("five_whys", "fishbone")
workflow.add_edge("fishbone", "root_causes")
workflow.add_edge("root_causes", "missing_evidence")
workflow.add_edge("missing_evidence", "capa")
workflow.add_edge("capa", END)

# Compile graph
rca_graph = workflow.compile()
