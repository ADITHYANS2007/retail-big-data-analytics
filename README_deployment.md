# Retail Big Data Analytics — Streamlit deployment

## Files required
Keep these files in the same folder:
- `app.py` (the Streamlit dashboard)
- `results.txt` (the Hadoop MapReduce output)
- `retail_sales.csv` (the cleaned UCI Online Retail data)
- `requirements.txt`

Do not upload the original Excel file or the `.venv` folder; they are not needed by this dashboard.

## Test locally
Activate your existing virtual environment, then run:

```powershell
pip install -r requirements.txt
streamlit run app.py
```

Streamlit will show a local address, usually `http://localhost:8501`.

## Deploy using Streamlit Community Cloud
1. Create/sign in to GitHub.
2. Create a new repository for this project.
3. Add `app.py`, `requirements.txt`, `results.txt`, and `retail_sales.csv` to the repository.
4. Open https://share.streamlit.io/ and sign in with GitHub.
5. Choose **Create app**, select the repository and branch, and set the main file path to `app.py`.
6. Deploy. When the build finishes, copy the public `https://...streamlit.app` URL and submit it to your faculty.

The cleaned CSV is about 43 MB, which is below GitHub's 100 MB per-file limit. Do not commit your `.venv` directory.
