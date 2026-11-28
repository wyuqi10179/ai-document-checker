# AI Document Checker — Yuqi's project

Upload a bill PDF -> AI extracts the important fields -> code checks for problems -> see the result and history.

## No, we do NOT build a model ourselves
We use an existing LLM through its API (for example OpenAI). We send the document text to the API and ask it to find the fields. That is the whole "AI" part. Training a model would take huge data, time and money, and junior AI jobs do not ask for that.

## Website + database?
Yes, a small website, and yes, a small database for history.

- Website: Streamlit (Python only, no HTML/CSS needed)
- Database: SQLite — just one file on the computer, `history.db`. No server to set up.
- What we store in history: upload date, file name, customer name, meter reading, usage, amount, due date, and which checks passed / failed. We do NOT store real customer data — only fake/sample bills we make ourselves.

## Steps we will build together
1. Make a fake sample bill and extract its fields (first with simple rules, then with the LLM API)
2. Add the check rules: usage spike, meter reading going backwards, missing amount
3. Build the website: upload page + result page + history page (from SQLite)
4. Highlight key information in the uploaded bill (yellow = key info, red = flagged value), then show an analysis verdict: "Needs additional attention" or "Looks OK"
5. Put it on GitHub with a README and screenshots, so recruiters can see it

## Run it
```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run app.py
```
Try `sample_bill.txt` (needs attention) and `sample_bill_ok.txt` (looks OK).
