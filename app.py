"""AI Document Checker — website, no API key needed yet.

Upload a bill (PDF or TXT) -> extract fields with simple rules ->
check for problems -> save to SQLite history -> view history.

Later we will replace extract_fields() with a real LLM API call.
The rest of the app will not change.
"""
import html
import re
import sqlite3
from datetime import datetime

import streamlit as st

DB = "history.db"

# ---------- database ----------

def init_db():
    conn = sqlite3.connect(DB)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS checks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            uploaded_at TEXT,
            file_name TEXT,
            customer_name TEXT,
            meter_reading REAL,
            usage REAL,
            amount REAL,
            due_date TEXT,
            result TEXT
        )"""
    )
    conn.commit()
    conn.close()


def save_result(file_name, fields, result):
    conn = sqlite3.connect(DB)
    conn.execute(
        "INSERT INTO checks (uploaded_at, file_name, customer_name, meter_reading, usage, amount, due_date, result) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (datetime.now().strftime("%Y-%m-%d %H:%M"), file_name, fields.get("customer_name"),
         fields.get("meter_reading"), fields.get("usage"), fields.get("amount"),
         fields.get("due_date"), "; ".join(result)),
    )
    conn.commit()
    conn.close()


def load_history():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM checks ORDER BY id DESC").fetchall()
    conn.close()
    return rows

# ---------- extraction (rules for now, LLM API later) ----------

def extract_fields(text):
    """Find fields with simple patterns. This is the part the LLM API will replace."""
    def find(pattern):
        m = re.search(pattern, text, re.IGNORECASE)
        return m.group(1).strip() if m else None

    def find_num(pattern):
        v = find(pattern)
        try:
            return float(v) if v else None
        except ValueError:
            return None

    return {
        "customer_name": find(r"Customer:\s*(.+)"),
        "meter_reading": find_num(r"Meter reading:\s*([\d.]+)"),
        "usage": find_num(r"Usage:\s*([\d.]+)"),
        "amount": find_num(r"Amount due:\s*\$?([\d.]+)"),
        "due_date": find(r"Due date:\s*(.+)"),
    }


def check_bill(fields, last_usage=12, last_reading=1220):
    """Same logic as Billing Verification Testing."""
    problems = []
    usage = fields.get("usage")
    reading = fields.get("meter_reading")
    if usage is not None and usage > last_usage * 2:
        problems.append(f"Usage {usage} is more than 2x last month ({last_usage})")
    if reading is not None and reading < last_reading:
        problems.append("Meter reading went backwards")
    if fields.get("amount") is None:
        problems.append("Amount is missing")
    return problems if problems else ["OK — no problems found"]


def analyse_bill(fields):
    """Decide: does this bill need additional attention? Return verdict + reasons."""
    problems = check_bill(fields)
    if problems == ["OK — no problems found"]:
        return "Looks OK", "No additional attention needed.", problems
    return "Needs additional attention", "Please check this bill before paying / issuing it.", problems


def highlight_bill(text, fields, problems):
    """Show the original bill with key info highlighted.

    Yellow = key information found. Red = a value that triggered a problem.
    Returns HTML for st.markdown(..., unsafe_allow_html=True).
    """
    # Which field values are flagged? Usage and meter reading are the usual suspects.
    flagged_values = set()
    for p in problems:
        if "Usage" in p and fields.get("usage") is not None:
            flagged_values.add(str(int(fields["usage"])) if float(fields["usage"]).is_integer() else str(fields["usage"]))
        if "Meter reading" in p and fields.get("meter_reading") is not None:
            flagged_values.add(str(int(fields["meter_reading"])) if float(fields["meter_reading"]).is_integer() else str(fields["meter_reading"]))

    escaped = html.escape(text)
    # Highlight each key value. Longest first, so "1265" is not matched inside a longer number.
    values = []
    for key in ("customer_name", "meter_reading", "usage", "amount", "due_date"):
        v = fields.get(key)
        if v is None:
            continue
        s = str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)
        values.append((s, s in flagged_values))
    values.sort(key=lambda x: len(x[0]), reverse=True)

    out = escaped
    for s, flagged in values:
        colour = "#ff6b6b" if flagged else "#ffe066"  # red = problem, yellow = key info
        style = f"background:{colour}; padding:0 3px; border-radius:3px; font-weight:bold;"
        out = out.replace(html.escape(s), f"<mark style='{style}'>{html.escape(s)}</mark>")
    return f"<div style='white-space: pre-wrap; font-family: monospace; line-height: 1.8;'>{out}</div>"

# ---------- website ----------

init_db()
st.set_page_config(page_title="AI Document Checker", layout="wide")
st.title("AI Document Checker")
st.write("Upload a bill, extract the important fields, and check for problems. No API key needed yet — extraction uses simple rules for now.")

page = st.sidebar.radio("Go to", ["Upload & Check", "History"])

if page == "Upload & Check":
    st.header("1. Upload a bill")
    st.write("Try the samples first: `sample_bill.txt` (usage spike — needs attention) or `sample_bill_ok.txt` (normal — looks OK).")
    uploaded = st.file_uploader("Choose a PDF or TXT bill", type=["pdf", "txt"])

    text = ""
    if uploaded is not None:
        if uploaded.name.endswith(".txt"):
            text = uploaded.read().decode("utf-8", errors="ignore")
        else:
            from pypdf import PdfReader
            reader = PdfReader(uploaded)
            text = "\n".join((p.extract_text() or "") for p in reader.pages)

    if text:
        fields = extract_fields(text)
        verdict, verdict_note, result = analyse_bill(fields)

        st.header("2. Key information — highlighted in your bill")
        st.write("🟡 Yellow = key information &nbsp;&nbsp; 🔴 Red = value that needs attention")
        st.markdown(highlight_bill(text, fields, result), unsafe_allow_html=True)

        st.header("3. Key information — table")
        st.table([{"Field": k, "Value": v} for k, v in fields.items()])

        st.header("4. Analysis — does this bill need additional attention?")
        if verdict == "Looks OK":
            st.success(f"✅ {verdict} — {verdict_note}")
        else:
            st.error(f"⚠️ {verdict} — {verdict_note}")
        for r in result:
            if r.startswith("OK"):
                st.write("• " + r)
            else:
                st.write("• ⚠️ " + r)

        if st.button("Save to history"):
            save_result(uploaded.name, fields, result)
            st.success("Saved. See it on the History page.")

elif page == "History":
    st.header("Past uploads")
    rows = load_history()
    if not rows:
        st.write("No uploads yet. Upload a bill first.")
    else:
        st.table([dict(r) for r in rows])
