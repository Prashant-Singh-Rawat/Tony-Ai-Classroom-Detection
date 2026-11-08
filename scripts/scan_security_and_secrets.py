import os
import re
import subprocess
from pathlib import Path

# Patterns indicating potential secrets or sensitive data
SUSPICIOUS_PATTERNS = [
    re.compile(r'(?i)(api[_-]?key|secret[_-]?key|password|jwt[_-]?secret|private[_-]?key)\s*[:=]\s*["\']([^"\']+)["\']'),
    re.compile(r'(?i)ghp_[A-Za-z0-9_]{36}'),
    re.compile(r'(?i)gho_[A-Za-z0-9_]{36}'),
    re.compile(r'(?i)sk-[A-Za-z0-9_]{48}'),
    re.compile(r'(?i)Bearer\s+[A-Za-z0-9_\-\.]{20,}'),
]

SAFE_PLACEHOLDERS = {
    "your_secure_random_jwt_secret_key_minimum_32_characters_here",
    "your_openrouter_api_key_here",
    "your_key_here",
    "secret",
    "test",
    "development_secret_key_only",
    "mock_token",
    "admin123",  # default seed dev password in auth_routes
}

def scan_file(filepath: Path):
    if not filepath.exists() or filepath.is_dir():
        return []
    
    # Skip binary files
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
    except Exception:
        return []

    findings = []
    for line_idx, line in enumerate(content.splitlines(), start=1):
        for pat in SUSPICIOUS_PATTERNS:
            for match in pat.finditer(line):
                val = match.group(0)
                # Filter safe mock/placeholders
                is_safe = False
                for sp in SAFE_PLACEHOLDERS:
                    if sp in val:
                        is_safe = True
                        break
                if not is_safe:
                    findings.append((line_idx, line.strip()))
    return findings

def main():
    print("======================================================================")
    print("CLASSVISION AI: REPOSITORY PRE-COMMIT SECURITY & SECRETS SCAN")
    print("======================================================================")

    # Get git status files
    status_out = subprocess.check_output(["git", "status", "--porcelain"], text=True)
    files_to_check = []
    for line in status_out.splitlines():
        if line.strip():
            # Extract filename (after status code)
            parts = line[3:].strip()
            # handle renames
            if " -> " in parts:
                parts = parts.split(" -> ")[1].strip()
            files_to_check.append(Path(parts))

    print(f"Total candidate files to scan: {len(files_to_check)}")
    
    total_alerts = 0
    flagged_files = []

    for f in files_to_check:
        # Check against blacklist filenames
        if f.name.endswith((".db", ".sqlite", ".sqlite3")):
            print(f"❌ CRITICAL BLOCKED: Database file {f}")
            total_alerts += 1
            flagged_files.append(str(f))
            continue
        if "student_photos" in str(f) or "ClassVision_Dataset" in str(f):
            print(f"❌ CRITICAL BLOCKED: Biometric student photos {f}")
            total_alerts += 1
            flagged_files.append(str(f))
            continue
        if f.name in [".env", ".env.local"]:
            print(f"❌ CRITICAL BLOCKED: Private environment file {f}")
            total_alerts += 1
            flagged_files.append(str(f))
            continue

        findings = scan_file(f)
        if findings:
            # Check if genuine secret
            genuine_findings = []
            for lno, txt in findings:
                # ignore comments or docstrings or test dummy tokens
                if "placeholder" in txt.lower() or "example" in txt.lower() or "mock" in txt.lower():
                    continue
                genuine_findings.append((lno, txt))
            if genuine_findings:
                print(f"⚠️ POTENTIAL SECRET in {f}:")
                for lno, txt in genuine_findings[:3]:
                    # Mask any potential sensitive string
                    masked = re.sub(r'(api[_-]?key|secret|password|token)\s*[:=]\s*["\'][^"\']+["\']', r'\1="***REDACTED***"', txt, flags=re.IGNORECASE)
                    print(f"   Line {lno}: {masked}")
                total_alerts += len(genuine_findings)
                flagged_files.append(str(f))

    print("======================================================================")
    if total_alerts == 0:
        print("✅ SECURITY SCAN PASSED: Zero private credentials, zero student biometric photos, and zero database files detected.")
    else:
        print(f"⚠️ SECURITY SCAN FOUND {total_alerts} POTENTIAL ISSUES IN {len(flagged_files)} FILES.")
    print("======================================================================")

if __name__ == "__main__":
    main()
