import os
import re
import pandas as pd

STANDARDIZED_PATH = "C:/Users/hemalatha/Desktop/attest-eda/data/standardized"
OUTPUT_CSV = "C:/Users/hemalatha/Desktop/attest-eda/data/logs_combined.csv"

def detect_status(line: str):
    """Detect PASS/FAIL/ABORT from a log line using smarter heuristics."""
    line_low = line.lower()

    if "pass" in line_low and "fail" not in line_low:
        return "PASS"
    elif "fail" in line_low or "error" in line_low or "failed" in line_low:
        return "FAIL"
    elif "abort" in line_low or "aborted" in line_low or "stopped" in line_low:
        return "ABORT"
    fail_phrases = [
        "test failed", "step failed", "execution failed", "unexpected error", "exception occurred"
    ]
    abort_phrases = [
        "timeout", "interrupted", "terminated", "stopped unexpectedly"
    ]
    pass_phrases = [
        "successfully completed", "execution passed", "step passed"
    ]

    for phrase in fail_phrases:
        if phrase in line_low:
            return "FAIL"
    for phrase in abort_phrases:
        if phrase in line_low:
            return "ABORT"
    for phrase in pass_phrases:
        if phrase in line_low:
            return "PASS"

    return None

def parse_generic(filepath, run_date, dut, suite, filename):
    """Fallback parser: store raw lines + outcome detection + heuristic timestamp/test_case extraction"""
    rows = []
    timestamp_pattern = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}")
    testcase_pattern = re.compile(r"(tc_\S+)", re.IGNORECASE)

    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        for i, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue

            status = detect_status(line)

            ts_match = timestamp_pattern.search(line)
            test_case_match = testcase_pattern.search(line)

            rows.append({
                "run_date": run_date,
                "dut": dut,
                "suite": suite,
                "filename": filename,
                "line_number": i,
                "timestamp": ts_match.group(0) if ts_match else None,
                "test_case_id": test_case_match.group(0) if test_case_match else None,
                "status": status,
                "error_msg": None if status == "PASS" else line if status else None,
                "raw_line": line
            })
    return rows

def parse_common(filepath, run_date, dut, suite, filename):
    """Parse structured logs with timestamp - testcase - status"""
    rows = []
    pattern = re.compile(
        r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\s*[-|]\s*(\S+)\s*[-|]\s*(PASS|FAIL|ABORT)(?:\s*[-|]\s*(.*))?",
        re.IGNORECASE
    )
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        for i, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            match = pattern.match(line)
            if match:
                timestamp, test_case_id, status, error_msg = match.groups()
                rows.append({
                    "run_date": run_date,
                    "dut": dut,
                    "suite": suite,
                    "filename": filename,
                    "line_number": i,
                    "timestamp": timestamp,
                    "test_case_id": test_case_id,
                    "status": status.upper(),
                    "error_msg": error_msg,
                    "raw_line": line
                })
            else:
                ts_match = re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", line)
                test_case_match = re.search(r"(tc_\S+)", line, re.IGNORECASE)
                status = detect_status(line)
                rows.append({
                    "run_date": run_date,
                    "dut": dut,
                    "suite": suite,
                    "filename": filename,
                    "line_number": i,
                    "timestamp": ts_match.group(0) if ts_match else None,
                    "test_case_id": test_case_match.group(0) if test_case_match else None,
                    "status": status,
                    "error_msg": None if status == "PASS" else line if status else None,
                    "raw_line": line
                })
    return rows

def convert_logs_to_csv(standardized_path, output_csv):
    all_rows = []

    for root, dirs, files in os.walk(standardized_path):
        for file in files:
            if file.endswith((".log", ".txt")):
                file_path = os.path.join(root, file)

                parts = os.path.relpath(file_path, standardized_path).split(os.sep)
                run_date = parts[0] if len(parts) > 0 else "unknown_date"
                dut = parts[1] if len(parts) > 1 else "generic_dut"
                suite = parts[2] if len(parts) > 2 else "unknown_suite"

                suite_lower = suite.lower()

                if suite_lower in {"ipv4", "ipv6-host", "tcp-xp-tec", "udp-tec", "rtpp", "lacp-tec", "sct", "v6bgp4"}:
                    rows = parse_common(file_path, run_date, dut, suite, file)
                else:
                    rows = parse_generic(file_path, run_date, dut, suite, file)

                all_rows.extend(rows)
    if all_rows:
        df = pd.DataFrame(all_rows)
        df.to_csv(output_csv, index=False)
        print(f"CSV generated successfully at: {output_csv}")
        print(f"Total lines parsed: {len(df)}")
        print("Status counts:")
        print(df["status"].value_counts(dropna=False))
    else:
        print("No logs were parsed. Please check log formats or folder structure.")

if __name__=="__main__":
    convert_logs_to_csv(STANDARDIZED_PATH, OUTPUT_CSV)
