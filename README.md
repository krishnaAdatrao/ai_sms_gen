# Event SMS Generator (Streamlit, no API key field)

This version hides the API key field and reads your key from a `.env` file or environment variables. It also validates the optional link and wraps the output message for readability.

## Files
- `app.py` — Streamlit app
- `requirements.txt` — dependencies
- `.env` — stores your `OPENAI_API_KEY`
- `README.md` — setup instructions

## Setup

1) Create and activate a virtual environment, then install:
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

2) Put your API key into `.env` (already included in this bundle).

3) Run the app:
```bash
streamlit run app.py
```

### Notes
- If the link you enter is not a valid `http` or `https` URL, it's ignored (not included and no char-limit reduction).
- The app never includes "Stop to End." in the model output.
- Output is visually wrapped, but the character count is from the unwrapped message.