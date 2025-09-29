import pandas as pd
import re

INPUT_CSV = "C:/Users/hemalatha/Desktop/attest-eda/data/logs_combined.csv"
OUTPUT_CSV = "C:/Users/hemalatha/Desktop/attest-eda/data/logs_preprocessed.csv"
TIMESTAMP_PATTERNS = [
    r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}",
    r"\d{2}:\d{2}:\d{2}",
    r"\d{8}-\d{6}"
]

TESTCASE_PATTERNS = [
    r"(tc[_\-]?[a-z0-9]+[_\-]?\d+)",
    r"(test[_\-]?case[_\-]?\d+)",
    r"(TC\d+)",
    r"(case[_\-]?\d+)",
    r"(scenario[_\-]?\d+)"
]

ENV_PATTERNS = {
    "dut_version": r"DUT[_\s]?(v?\d+(\.\d+)*)",
    "os_version": r"(Linux|Windows|Ubuntu)[^\s]*",
    "config": r"config[:=]\s*([a-zA-Z0-9_\-\.]+)"
}
def extract_first_match(text, patterns):
    if pd.isna(text):
        return None
    for pat in patterns:
        m = re.search(pat, str(text), re.IGNORECASE)
        if m:
            return m.group(0)
    return None
def normalize_status(status):
    if pd.isna(status):
        return None
    s = str(status).strip().lower()
    if "pass" in s:
        return "PASS"
    if "fail" in s:
        return "FAIL"
    if "abort" in s:
        return "ABORT"
    return None
def categorize_error(msg):
    if pd.isna(msg):
        return None
    msg = msg.lower()
    if "timeout" in msg:
        return "Timeout"
    if "connection" in msg or "network" in msg:
        return "Network Error"
    if "not found" in msg or "missing" in msg:
        return "Missing Resource"
    if "permission" in msg or "denied" in msg:
        return "Permission Error"
    return "Other"
def main():
    df = pd.read_csv(INPUT_CSV)
    print("Initial shape:", df.shape)

    df["status"] = df["status"].apply(normalize_status)
    df = df[df["status"].notna()].copy()

    if "timestamp" in df.columns:
        df["timestamp"] = df.apply(
            lambda row: extract_first_match(row["raw_line"], TIMESTAMP_PATTERNS) if pd.isna(row["timestamp"]) else row["timestamp"],
            axis=1
        )
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")

    df["test_case_id"] = df.apply(
        lambda row: extract_first_match(row["raw_line"], TESTCASE_PATTERNS) if pd.isna(row["test_case_id"]) else row["test_case_id"],
        axis=1
    )
    df["test_case_id"].fillna(df["filename"], inplace=True)
    df["error_category"] = df["error_msg"].apply(categorize_error)

    for col, pat in ENV_PATTERNS.items():
        df[col] = df.groupby("filename")["raw_line"].transform(
            lambda lines: next((re.search(pat, str(x)).group(0) for x in lines if re.search(pat, str(x))), None)
        )
    df[["dut_version", "os_version", "config"]] = (
        df.groupby("suite")[["dut_version", "os_version", "config"]]
          .ffill().bfill()
    )
    def infer_config(row):
        if pd.notna(row["config"]):
            return row["config"]
        fname = str(row["filename"]).lower()
        if "dtmf" in fname: return "DTMF"
        if "ptp" in fname: return "PTP"
        if "ipv6" in fname: return "IPv6"
        if "ipv4" in fname: return "IPv4"
        if "sip" in fname: return "SIP"
        if "lacp" in fname: return "LACP"
        if "tcp" in fname: return "TCP"
        if "udp" in fname: return "UDP"
        if "sct" in fname: return "SCTP"
        return None

    df["config"] = df.apply(infer_config, axis=1)
    df["dut_version"].fillna("Unknown_DUT", inplace=True)
    df["os_version"].fillna("Unknown_OS", inplace=True)
    df["config"].fillna("Default_Config", inplace=True)

    df = df[df["timestamp"].notna()]
    df = df[df["test_case_id"].notna()]
    df.loc[df["status"] == "PASS", "error_msg"] = df.loc[df["status"] == "PASS", "error_msg"].fillna("No Error")
    df.loc[df["status"] == "PASS", "error_category"] = df.loc[df["status"] == "PASS", "error_category"].fillna("None")
    df.drop_duplicates(inplace=True)
    df.to_csv(OUTPUT_CSV, index=False)
    print(f"Cleaned dataset saved → {OUTPUT_CSV}")

    print("\nFinal Missing values:\n", df.isna().sum())
if __name__ == "__main__":
    main()
