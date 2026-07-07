# Agentic AI Caption Generator

A Streamlit app that uses chained "agents" powered by the Groq API to
generate scroll-stopping social media captions — from a **short text idea**
or from an **uploaded photo**.

## Project structure

```
agentic-caption-generator/
├── app.py                     # main application (UI + agent logic)
├── style.css                  # external stylesheet
├── templates/
│   ├── caption_box.html       # caption card markup
│   └── copy_button.html       # copy-to-clipboard button + its own CSS
├── requirements.txt           # Python dependencies
├── .env                       # your local Groq API key (edit this)
├── .env.example                # template — safe to commit to git
├── .gitignore                  # ignores .env so your key never leaks
└── README.md
```

## How it works

- **Text mode:** Agent 1 (Prompt Refiner) expands your 1-3 line idea into a
  detailed creative brief → Agent 2 (Caption Writer) turns that brief into
  3 distinct, emoji-rich captions.
- **Photo mode:** Agent 0 (Vision Agent) looks at your uploaded photo and
  writes a detailed description → that description flows through Agent 1
  and Agent 2 exactly as above.

## Run locally

```bash
# 1. Unzip this project and cd into the folder
cd agentic-caption-generator

# 2. (Recommended) create a virtual environment
python -m venv venv
source venv/bin/activate      # on Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Add your Groq API key
#    Open the .env file and replace the placeholder:
#    GROQ_API_KEY=gsk_your_actual_key_here
#    Get a free key at https://console.groq.com/keys

# 5. Run the app
streamlit run app.py
```

The app reads `GROQ_API_KEY` from `.env` automatically at startup (via
`python-dotenv`) and pre-fills the sidebar field. You can still paste a
different key into the sidebar at any time to override it.

⚠️ **Never commit your real `.env` file.** It's already listed in
`.gitignore`. Share `.env.example` instead — it's just a template with no
real key in it.

## Deploy on Streamlit Cloud

`.env` files aren't used on Streamlit Cloud — use the **Secrets** manager
instead:

1. Push this folder to a GitHub repo (your real `.env` will be excluded
   automatically thanks to `.gitignore`).
2. Go to https://share.streamlit.io → **New app** → select your repo/branch
   → set the main file to `app.py`.
3. Open **Settings → Secrets** for the app and add:

   ```toml
   GROQ_API_KEY = "gsk_your_actual_key_here"
   ```

4. Save. The app checks, in order: `.env` (local) → Streamlit Secrets
   (cloud) → the manual sidebar field — so it works the same way in both
   environments without any code changes.

## Customizing the look

- Edit `style.css` to change colors, spacing, fonts, etc. — it's loaded
  fresh on every run, so changes appear immediately on refresh.
- Edit `templates/caption_box.html` or `templates/copy_button.html` to
  change the markup of the caption cards or copy button.

## Notes

- Photo mode uses a Groq **vision** model (`meta-llama/llama-4-scout...` by
  default) to describe the image before handing it to the text agents.
- You can switch text/vision models and caption tone from the sidebar at
  any time.
