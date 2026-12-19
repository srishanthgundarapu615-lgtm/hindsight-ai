# Hindsight AI

Hindsight AI is a Streamlit app with Gemini-powered conversations, local account
storage, saved interests, conversation memory, and customer follow-up reminders.

## Run locally

1. Install Python 3.10 or newer.
2. Create and activate a virtual environment:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env` and add your own Gemini API key to
   `GEMINI_API_KEY`.
5. Start the app:

   ```powershell
   streamlit run app.py
   ```

Accounts, conversation memory, and follow-ups are stored in local SQLite files
inside `data/`. The project archive intentionally does not include those files;
each user creates a new account on their own computer.

Never share a populated `.env` file or API key.
