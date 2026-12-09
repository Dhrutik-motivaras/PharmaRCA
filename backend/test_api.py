import io
import sys
import re
import requests
from typing import Dict, Any, List

# Base URL for local FastAPI backend
BASE_URL = "http://127.0.0.1:8000"


def check_server_running() -> bool:
    """Verifies that the FastAPI server is running before executing tests."""
    try:
        r = requests.get(f"{BASE_URL}/docs", timeout=3)
        return r.status_code == 200
    except requests.exceptions.RequestException:
        return False


def make_in_memory_pdf(text: str = "Deviation Report Batch 102") -> bytes:
    """Generates a small valid PDF in memory containing raw text."""
    content = f"BT /F1 12 Tf 72 712 Td ({text}) Tj ET"
    stream_len = len(content)
    pdf_str = f"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>
endobj
4 0 obj
<< /Length {stream_len} >>
stream
{content}
endstream
endobj
5 0 obj
<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>
endobj
xref
0 6
0000000000 65535 f 
0000000009 00000 n 
0000000058 00000 n 
0000000115 00000 n 
0000000266 00000 n 
0000000348 00000 n 
trailer
<< /Size 6 /Root 1 0 R >>
startxref
427
%%EOF
"""
    return pdf_str.encode("latin-1")


def make_empty_pdf() -> bytes:
    """Generates a valid PDF in memory with no text content."""
    pdf_empty = b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>
endobj
xref
0 4
0000000000 65535 f 
0000000009 00000 n 
0000000058 00000 n 
0000000115 00000 n 
trailer
<< /Size 4 /Root 1 0 R >>
startxref
190
%%EOF
"""
    return pdf_empty


def is_test_result_cause(cause_str: str) -> bool:
    """
    Checks whether a fishbone cause entry is merely an effect or test result
    (e.g. 'assay 97.1%', 'out of specification', 'failed assay', 'impurity b 0.32%').
    """
    lower = cause_str.lower().strip()
    patterns = [
        r"assay\s*(?:is|was|of)?\s*97\.1",
        r"impurity\s*b\s*(?:is|was|at)?\s*0\.32",
        r"failed\s*assay",
        r"failed\s*test",
        r"product\s*failed",
        r"out\s*of\s*spec(?:ification)?",
        r"\boos\b"
    ]
    for pat in patterns:
        if re.search(pat, lower):
            return True
    return False


VALID_6M = {"Man", "Machine", "Material", "Method", "Measurement", "Environment"}
PROHIBITED_CAPA_TERMS = ["reprocess", "re-process", "rework", "re-crystalliz", "recrystalliz"]


def validate_rca_common(data: dict) -> List[str]:
    """Validates common quality rules across all test responses."""
    reasons = []

    # 1. Expected keys
    expected_keys = [
        "form", "five_whys", "fishbone", "root_causes",
        "contributing_factors", "missing_evidence", "capa"
    ]
    for k in expected_keys:
        if k not in data:
            reasons.append(f"Missing key '{k}'")

    root_causes = data.get("root_causes", [])
    rc_ids = {rc.get("id") for rc in root_causes if isinstance(rc, dict) and rc.get("id")}

    # 2. Every category is one of the 6M
    for rc in root_causes:
        if isinstance(rc, dict):
            cat = rc.get("category")
            if cat not in VALID_6M:
                reasons.append(f"Root cause {rc.get('id')} has invalid category '{cat}' (must be one of {VALID_6M})")
            status_val = rc.get("evidence_status")
            if status_val not in ["supported", "unconfirmed"]:
                reasons.append(f"Root cause {rc.get('id')} has invalid evidence_status: '{status_val}'")

    # 3. Fishbone: 6 categories, no test results, no duplicate cause across categories
    fb = data.get("fishbone", {})
    fb_cats = ["man", "machine", "material", "method", "measurement", "environment"]
    seen_fb_causes = set()
    for cat in fb_cats:
        if cat not in fb or not isinstance(fb[cat], list):
            reasons.append(f"fishbone missing category '{cat}'")
        else:
            for cause in fb[cat]:
                c_str = str(cause).strip()
                if is_test_result_cause(c_str):
                    reasons.append(f"fishbone '{cat}' contains test result: '{cause}'")
                if c_str:
                    c_lower = c_str.lower()
                    if c_lower in seen_fb_causes:
                        reasons.append(f"fishbone cause '{c_str}' appears in multiple categories")
                    seen_fb_causes.add(c_lower)

    # 4. Missing evidence: max 8 items, non-empty, every related_cause points to existing root cause id
    missing_evidence = data.get("missing_evidence", [])
    if not missing_evidence:
        reasons.append("missing_evidence is empty")
    if len(missing_evidence) > 8:
        reasons.append(f"missing_evidence has {len(missing_evidence)} items, max allowed is 8")

    for me in missing_evidence:
        if isinstance(me, dict):
            rel_id = me.get("related_cause")
            if rel_id not in rc_ids:
                reasons.append(f"missing_evidence '{me.get('item')}' has invalid related_cause '{rel_id}' (valid: {rc_ids})")

    # 5. CAPA: required fields, linked_root_cause must be valid id, no reprocess/rework/re-crystallize
    capas = data.get("capa", [])
    if not capas:
        reasons.append("capa is empty")
    capa_linked_ids = set()
    for c in capas:
        if isinstance(c, dict):
            for field in ["type", "action", "explanation", "linked_root_cause", "status"]:
                if field not in c or c[field] is None:
                    reasons.append(f"CAPA item missing '{field}'")
                    break

            linked_id = c.get("linked_root_cause")
            if linked_id not in rc_ids:
                reasons.append(f"CAPA '{c.get('action')}' links to non-existent root cause '{linked_id}' (valid: {rc_ids})")
            else:
                capa_linked_ids.add(linked_id)

            act_lower = str(c.get("action", "")).lower()
            for term in PROHIBITED_CAPA_TERMS:
                if term in act_lower:
                    reasons.append(f"CAPA action contains prohibited batch disposition term '{term}': '{c.get('action')}'")

    # 6. At least one CAPA action per root cause
    for rc_id in rc_ids:
        if rc_id not in capa_linked_ids:
            reasons.append(f"Root cause '{rc_id}' has no linked CAPA action")

    return reasons


def run_tests():
    print("=" * 70)
    print("Starting PharmaRCA API Test Suite")
    print("=" * 70)

    if not check_server_running():
        print(f"\n[FAIL] Server is NOT running at {BASE_URL}.")
        print("Please start the backend server first using:")
        print("    .\\venv\\Scripts\\Activate.ps1; uvicorn main:app --reload")
        sys.exit(1)

    print(f"[OK] Server is reachable at {BASE_URL}\n")

    results = []
    created_investigation_ids = []

    # -------------------------------------------------------------------------
    # TEST 1: Metformin Tray Dryer OOT / Calibration Gap / Old SOP
    # -------------------------------------------------------------------------
    test_1_name = "Test 1: Metformin Tray Dryer 78C vs 60C limit"
    test_1_text = (
        "Metformin API batch MF-2024-001 tray dryer TD-04 temperature reached 78C "
        "vs 60C limit during final drying stage. Temperature controller was calibrated "
        "14 months ago (calibration overdue). New operator was trained on outdated SOP "
        "rev 3 instead of rev 5. Final API assay was 97.1% (limit 98.0-102.0%)."
    )

    t1_pass = True
    t1_reasons = []

    try:
        r = requests.post(f"{BASE_URL}/api/analyze", json={"text": test_1_text}, timeout=180)
        if r.status_code != 200:
            t1_pass = False
            t1_reasons.append(f"HTTP status {r.status_code}: {r.text}")
            data1 = {}
        else:
            data1 = r.json()

        # Run common quality rules (6M categories, no broken links, no reprocess/rework in CAPA, max 8 missing evidence)
        common_errs = validate_rca_common(data1)
        if common_errs:
            t1_pass = False
            t1_reasons.extend(common_errs)

        form = data1.get("form", {})
        if not form.get("title"):
            t1_pass = False
            t1_reasons.append("title is empty or null")

        sev = form.get("severity")
        if sev not in ["Major", "Critical"]:
            t1_pass = False
            t1_reasons.append(f"severity was '{sev}', expected Major or Critical")

        # Five whys: no answer equals "No direct evidence"
        five_whys = data1.get("five_whys", [])
        for why in five_whys:
            if str(why.get("answer", "")).strip().lower() == "no direct evidence":
                t1_pass = False
                t1_reasons.append("five_whys contains answer 'No direct evidence'")
                break

        # In Test 1, calibration gap is supported
        root_causes = data1.get("root_causes", [])
        calib_supported = False
        for rc in root_causes:
            status_val = rc.get("evidence_status")
            desc_combined = (str(rc.get("description", "")) + " " + str(rc.get("supporting_evidence", ""))).lower()
            if "calibrat" in desc_combined or "controller" in desc_combined or "14 months" in desc_combined:
                if status_val == "supported":
                    calib_supported = True

        if not calib_supported:
            t1_pass = False
            t1_reasons.append("Calibration gap root cause was not marked with evidence_status 'supported'")

    except Exception as e:
        t1_pass = False
        t1_reasons.append(f"Exception during test: {e}")

    results.append((test_1_name, t1_pass, "; ".join(t1_reasons)))
    print(f"[{'PASS' if t1_pass else 'FAIL'}] {test_1_name}")
    if not t1_pass:
        print(f"       Details: {'; '.join(t1_reasons)}")

    # -------------------------------------------------------------------------
    # TEST 2: Atorvastatin Impurity B / Solvent Supplier CoA / Cooling Rate
    # -------------------------------------------------------------------------
    test_2_name = "Test 2: Atorvastatin Impurity B 0.32% vs NMT 0.15%"
    test_2_text = (
        "Atorvastatin Calcium batch AT-9912: Impurity B observed at 0.32% vs NMT 0.15% specification. "
        "A new solvent supplier (SolvCorp) was used for ethyl acetate, tested by CoA only without in-house "
        "verification testing. Crystallization cooling rate was faster than validated range "
        "(1.8 C/min vs validated 0.5-1.0 C/min)."
    )

    t2_pass = True
    t2_reasons = []

    try:
        r = requests.post(f"{BASE_URL}/api/analyze", json={"text": test_2_text}, timeout=180)
        if r.status_code != 200:
            t2_pass = False
            t2_reasons.append(f"HTTP status {r.status_code}: {r.text}")
            data2 = {}
        else:
            data2 = r.json()

        common_errs = validate_rca_common(data2)
        if common_errs:
            t2_pass = False
            t2_reasons.extend(common_errs)

        form = data2.get("form", {})
        if not form.get("title"):
            t2_pass = False
            t2_reasons.append("title is empty or null")

        sev = form.get("severity")
        if sev not in ["Major", "Critical"]:
            t2_pass = False
            t2_reasons.append(f"severity was '{sev}', expected Major or Critical")

        five_whys = data2.get("five_whys", [])
        for why in five_whys:
            if str(why.get("answer", "")).strip().lower() == "no direct evidence":
                t2_pass = False
                t2_reasons.append("five_whys contains answer 'No direct evidence'")
                break

    except Exception as e:
        t2_pass = False
        t2_reasons.append(f"Exception during test: {e}")

    results.append((test_2_name, t2_pass, "; ".join(t2_reasons)))
    print(f"[{'PASS' if t2_pass else 'FAIL'}] {test_2_name}")
    if not t2_pass:
        print(f"       Details: {'; '.join(t2_reasons)}")

    # -------------------------------------------------------------------------
    # TEST 3: Intermediate X charged instead of Y in reactor R-301
    # -------------------------------------------------------------------------
    test_3_name = "Test 3: Intermediate X charged instead of Intermediate Y in R-301"
    test_3_text = (
        "Email from Production Shift Supervisor: Urgent notification regarding reactor R-301. "
        "During synthesis of next intermediate, Intermediate X was accidentally charged instead of Intermediate Y. "
        "Both drums had similar blue labels and were staged adjacent to each other in the compounding airlock. "
        "Process was halted before heating."
    )

    t3_pass = True
    t3_reasons = []

    try:
        r = requests.post(f"{BASE_URL}/api/analyze", json={"text": test_3_text}, timeout=180)
        if r.status_code != 200:
            t3_pass = False
            t3_reasons.append(f"HTTP status {r.status_code}: {r.text}")
            data3 = {}
        else:
            data3 = r.json()

        common_errs = validate_rca_common(data3)
        if common_errs:
            t3_pass = False
            t3_reasons.extend(common_errs)

        form = data3.get("form", {})
        if not form.get("title"):
            t3_pass = False
            t3_reasons.append("title is empty or null")

        # product_name must be null (only Intermediate X / Y mentioned)
        prod_name = form.get("product_name")
        if prod_name is not None and prod_name != "" and prod_name != "null":
            t3_pass = False
            t3_reasons.append(f"product_name should be null for intermediate, got '{prod_name}'")

        sev = form.get("severity")
        if sev not in ["Major", "Critical"]:
            t3_pass = False
            t3_reasons.append(f"severity was '{sev}', expected Major or Critical (wrong material processed)")

        five_whys = data3.get("five_whys", [])
        for why in five_whys:
            if str(why.get("answer", "")).strip().lower() == "no direct evidence":
                t3_pass = False
                t3_reasons.append("five_whys contains answer 'No direct evidence'")
                break

    except Exception as e:
        t3_pass = False
        t3_reasons.append(f"Exception during test: {e}")

    results.append((test_3_name, t3_pass, "; ".join(t3_reasons)))
    print(f"[{'PASS' if t3_pass else 'FAIL'}] {test_3_name}")
    if not t3_pass:
        print(f"       Details: {'; '.join(t3_reasons)}")

    # -------------------------------------------------------------------------
    # TEST 4: Vague input text
    # -------------------------------------------------------------------------
    test_4_name = "Test 4: Vague input ('Product failed a test yesterday. Please check.')"
    test_4_text = "Product failed a test yesterday. Please check."

    t4_pass = True
    t4_reasons = []

    try:
        r = requests.post(f"{BASE_URL}/api/analyze", json={"text": test_4_text}, timeout=180)
        if r.status_code != 200:
            t4_pass = False
            t4_reasons.append(f"HTTP status {r.status_code}: {r.text}")
            data4 = {}
        else:
            data4 = r.json()

        common_errs = validate_rca_common(data4)
        if common_errs:
            t4_pass = False
            t4_reasons.extend(common_errs)

        form = data4.get("form", {})
        if not form.get("title"):
            t4_pass = False
            t4_reasons.append("title is empty or null")

        # Must not invent batch number, equipment, or numbers
        batch_no = form.get("batch_number")
        if batch_no is not None and batch_no != "" and batch_no != "null":
            t4_pass = False
            t4_reasons.append(f"Invented batch_number: '{batch_no}'")

        equipment = form.get("equipment")
        if equipment is not None and equipment != "" and equipment != "null":
            t4_pass = False
            t4_reasons.append(f"Invented equipment: '{equipment}'")

        # Must have many missing_evidence items (at least 3)
        missing_ev = data4.get("missing_evidence", [])
        if len(missing_ev) < 3:
            t4_pass = False
            t4_reasons.append(f"Expected many missing_evidence items (>=3), got {len(missing_ev)}")

    except Exception as e:
        t4_pass = False
        t4_reasons.append(f"Exception during test: {e}")

    results.append((test_4_name, t4_pass, "; ".join(t4_reasons)))
    print(f"[{'PASS' if t4_pass else 'FAIL'}] {test_4_name}")
    if not t4_pass:
        print(f"       Details: {'; '.join(t4_reasons)}")

    # -------------------------------------------------------------------------
    # ERROR CASES
    # -------------------------------------------------------------------------
    # Error Case 1: Empty text -> 400
    ec1_name = "Error Case: Empty text rejection (HTTP 400)"
    ec1_pass = True
    try:
        r = requests.post(f"{BASE_URL}/api/analyze", json={"text": ""}, timeout=10)
        if r.status_code != 400:
            ec1_pass = False
            reason = f"Expected 400, got {r.status_code}"
        else:
            reason = ""
    except Exception as e:
        ec1_pass = False
        reason = str(e)
    results.append((ec1_name, ec1_pass, reason))
    print(f"[{'PASS' if ec1_pass else 'FAIL'}] {ec1_name}")

    # Error Case 2: Non-PDF file upload -> 400
    ec2_name = "Error Case: Non-PDF upload rejection (HTTP 400)"
    ec2_pass = True
    try:
        files = {"file": ("report.txt", b"plain text content", "text/plain")}
        r = requests.post(f"{BASE_URL}/api/extract-text", files=files, timeout=10)
        if r.status_code != 400:
            ec2_pass = False
            reason = f"Expected 400, got {r.status_code}"
        else:
            reason = ""
    except Exception as e:
        ec2_pass = False
        reason = str(e)
    results.append((ec2_name, ec2_pass, reason))
    print(f"[{'PASS' if ec2_pass else 'FAIL'}] {ec2_name}")

    # Error Case 3: Empty text PDF -> 400 ("No text found in this PDF")
    ec3_name = "Error Case: Scanned/empty PDF without text (HTTP 400)"
    ec3_pass = True
    try:
        files = {"file": ("empty.pdf", make_empty_pdf(), "application/pdf")}
        r = requests.post(f"{BASE_URL}/api/extract-text", files=files, timeout=10)
        if r.status_code != 400 or "No text found in this PDF" not in r.text:
            ec3_pass = False
            reason = f"Expected 400 with 'No text found in this PDF', got {r.status_code}: {r.text}"
        else:
            reason = ""
    except Exception as e:
        ec3_pass = False
        reason = str(e)
    results.append((ec3_name, ec3_pass, reason))
    print(f"[{'PASS' if ec3_pass else 'FAIL'}] {ec3_name}")

    # Valid PDF Upload -> 200 with text
    vp_name = "Valid PDF Upload: Memory PDF text extraction (HTTP 200)"
    vp_pass = True
    try:
        sample_text = "Deviation Report Batch 102"
        files = {"file": ("deviation.pdf", make_in_memory_pdf(sample_text), "application/pdf")}
        r = requests.post(f"{BASE_URL}/api/extract-text", files=files, timeout=10)
        if r.status_code != 200 or sample_text not in r.json().get("text", ""):
            vp_pass = False
            reason = f"Expected 200 with extracted text, got {r.status_code}: {r.text}"
        else:
            reason = ""
    except Exception as e:
        vp_pass = False
        reason = str(e)
    results.append((vp_name, vp_pass, reason))
    print(f"[{'PASS' if vp_pass else 'FAIL'}] {vp_name}")

    # -------------------------------------------------------------------------
    # ROUND TRIP: POST, GET, PUT, GET, Cleanup
    # -------------------------------------------------------------------------
    rt_name = "Round Trip: Save investigation, GET, PUT edit, GET again"
    rt_pass = True
    rt_reasons = []

    try:
        # Prepare payload from Test 1 data or default test structure
        inv_payload = {
            "form": data1.get("form", {
                "title": "Metformin Dryer Temperature Excursion",
                "batch_number": "MF-2024-001",
                "product_name": "Metformin API",
                "process_stage": "Drying",
                "equipment": "TD-04",
                "severity": "Major"
            }),
            "five_whys": data1.get("five_whys", []),
            "fishbone": data1.get("fishbone", {}),
            "root_causes": data1.get("root_causes", [
                {"id": "rc1", "description": "Controller calibration overdue", "evidence_status": "supported"}
            ]),
            "contributing_factors": data1.get("contributing_factors", ["Outdated SOP"]),
            "missing_evidence": data1.get("missing_evidence", [{"item": "Logbook", "reason": "Verification"}]),
            "capa": data1.get("capa", [
                {"type": "Corrective", "action": "Calibrate TD-04", "linked_root_cause": "rc1", "status": "Proposed"}
            ]),
            "source_text": test_1_text
        }

        # 1. POST
        r_post = requests.post(f"{BASE_URL}/api/investigations", json=inv_payload, timeout=10)
        if r_post.status_code not in [200, 201]:
            rt_pass = False
            rt_reasons.append(f"POST /api/investigations returned {r_post.status_code}: {r_post.text}")
            created_id = None
        else:
            saved_data = r_post.json()
            created_id = saved_data.get("id")
            rca_number_1 = saved_data.get("rca_number")
            if not created_id or not rca_number_1:
                rt_pass = False
                rt_reasons.append(f"POST did not return id and rca_number: {saved_data}")
            else:
                created_investigation_ids.append(created_id)

                # 2. GET back and compare
                r_get1 = requests.get(f"{BASE_URL}/api/investigations/{created_id}", timeout=10)
                if r_get1.status_code != 200:
                    rt_pass = False
                    rt_reasons.append(f"GET /api/investigations/{created_id} returned {r_get1.status_code}")
                else:
                    fetched1 = r_get1.json()
                    if fetched1.get("rca_number") != rca_number_1:
                        rt_pass = False
                        rt_reasons.append(f"rca_number mismatch: {fetched1.get('rca_number')} != {rca_number_1}")

                    # Check that root_cause id and capa linked_root_cause, status were preserved
                    rc_list = fetched1.get("root_causes", [])
                    if rc_list and "id" not in rc_list[0]:
                        rt_pass = False
                        rt_reasons.append("root_causes[0] lost 'id' attribute in DB round trip")

                    capa_list = fetched1.get("capa", [])
                    if capa_list:
                        if "linked_root_cause" not in capa_list[0]:
                            rt_pass = False
                            rt_reasons.append("capa[0] lost 'linked_root_cause' in DB round trip")
                        if "status" not in capa_list[0]:
                            rt_pass = False
                            rt_reasons.append("capa[0] lost 'status' in DB round trip")

                # 3. PUT an edit
                import copy
                edit_payload = copy.deepcopy(inv_payload)
                edit_payload["title"] = "Updated Title after Investigation QA Review"
                if "form" in edit_payload and isinstance(edit_payload["form"], dict):
                    edit_payload["form"]["title"] = "Updated Title after Investigation QA Review"
                edit_payload["status"] = "in_review"

                r_put = requests.put(f"{BASE_URL}/api/investigations/{created_id}", json=edit_payload, timeout=10)
                if r_put.status_code != 200:
                    rt_pass = False
                    rt_reasons.append(f"PUT /api/investigations/{created_id} returned {r_put.status_code}")
                else:
                    # 4. GET again and confirm same rca_number and updated data
                    r_get2 = requests.get(f"{BASE_URL}/api/investigations/{created_id}", timeout=10)
                    if r_get2.status_code != 200:
                        rt_pass = False
                        rt_reasons.append(f"Second GET returned {r_get2.status_code}")
                    else:
                        fetched2 = r_get2.json()
                        if fetched2.get("rca_number") != rca_number_1:
                            rt_pass = False
                            rt_reasons.append(f"rca_number changed after PUT: {fetched2.get('rca_number')} vs {rca_number_1}")
                        if fetched2.get("title") != "Updated Title after Investigation QA Review":
                            rt_pass = False
                            rt_reasons.append(f"title was not updated: '{fetched2.get('title')}'")
                        if fetched2.get("status") != "in_review":
                            rt_pass = False
                            rt_reasons.append(f"status was not updated: '{fetched2.get('status')}'")

    except Exception as e:
        rt_pass = False
        rt_reasons.append(f"Exception during round trip: {e}")

    results.append((rt_name, rt_pass, "; ".join(rt_reasons)))
    print(f"[{'PASS' if rt_pass else 'FAIL'}] {rt_name}")
    if not rt_pass:
        print(f"       Details: {'; '.join(rt_reasons)}")

    # -------------------------------------------------------------------------
    # CLEANUP: Delete ONLY rows created by this script using direct SQLAlchemy
    # -------------------------------------------------------------------------
    if created_investigation_ids:
        print(f"\nCleaning up created test investigation row(s): {created_investigation_ids}...")
        try:
            from db import SessionLocal
            from models import Investigation
            db = SessionLocal()
            try:
                deleted_count = db.query(Investigation).filter(Investigation.id.in_(created_investigation_ids)).delete(synchronize_session=False)
                db.commit()
                print(f"[OK] Successfully deleted {deleted_count} test row(s). Existing rows untouched.")
            finally:
                db.close()
        except Exception as e:
            print(f"[WARN] Failed to delete test rows via SQLAlchemy: {e}")

    # -------------------------------------------------------------------------
    # SUMMARY TABLE
    # -------------------------------------------------------------------------
    print("\n" + "=" * 70)
    print("TEST SUITE SUMMARY")
    print("=" * 70)
    all_passed = True
    for name, passed, reason in results:
        status_str = "PASS" if passed else "FAIL"
        if not passed:
            all_passed = False
            print(f"{status_str:<6} | {name}")
            print(f"       | Reason: {reason}")
        else:
            print(f"{status_str:<6} | {name}")
    print("=" * 70)
    print(f"Final Result: {'ALL TESTS PASSED' if all_passed else 'SOME TESTS FAILED'}")

    return all_passed


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
