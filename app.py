"""
Agentic AI Caption Generator
============================

A Streamlit application that uses chained "agents" powered by the Groq API
to turn a short idea (typed OR a photo) into three polished, emoji-rich
social media captions.

Agent 0 (Vision)          -> (photo mode only) describes the uploaded image.
Agent 1 (Prompt Refiner)  -> expands the input into a rich creative brief.
Agent 2 (Caption Writer)  -> produces 3 distinct, ready-to-post captions.

Project layout:
    app.py                      <- this file
    style.css                   <- external stylesheet
    templates/caption_box.html  <- caption card template
    templates/copy_button.html  <- copy-to-clipboard button template
    .env                        <- local secrets (GROQ_API_KEY=...)
    .env.example                <- template to copy into .env
    requirements.txt            <- dependencies

Run locally:
    pip install -r requirements.txt
    streamlit run app.py

Deploy on Streamlit Cloud:
    See README.md for how to set GROQ_API_KEY in the Secrets manager.
"""

import base64
import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from groq import Groq

# --------------------------------------------------------------------------
# Paths & Environment
# --------------------------------------------------------------------------
BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")  # reads GROQ_API_KEY from .env for local runs


def load_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


# --------------------------------------------------------------------------
# Page Configuration
# --------------------------------------------------------------------------
st.set_page_config(
    page_title="Agentic AI Caption Generator",
    page_icon="✨",
    layout="centered",
    initial_sidebar_state="expanded",
)

# Load external stylesheet
css = load_text(BASE_DIR / "style.css")
st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)

# Load external HTML templates (used with .format(...) later)
CAPTION_BOX_TEMPLATE = load_text(BASE_DIR / "templates" / "caption_box.html")
COPY_BUTTON_TEMPLATE = load_text(BASE_DIR / "templates" / "copy_button.html")


# --------------------------------------------------------------------------
# API Key resolution: .env (local) -> Streamlit Secrets (cloud) -> manual entry
# --------------------------------------------------------------------------
def get_default_api_key() -> str:
    # 1. Local development: value loaded from .env into the environment
    env_key = os.environ.get("GROQ_API_KEY", "")
    if env_key and not env_key.startswith("gsk_your_actual_key_here"):
        return env_key

    # 2. Streamlit Cloud: value set in the app's Secrets manager
    if hasattr(st, "secrets"):
        try:
            return st.secrets.get("GROQ_API_KEY", "")
        except Exception:
            return ""

    return ""


# --------------------------------------------------------------------------
# Sidebar: API Key + Settings
# --------------------------------------------------------------------------
with st.sidebar:
    st.header("🔑 Configuration")

    api_key = st.text_input(
        "Groq API Key",
        value=get_default_api_key(),
        type="password",
        placeholder="gsk_...",
        help="Loaded automatically from .env locally, or from Streamlit "
             "Secrets when deployed. You can also paste one here directly.",
    )

    model_choice = st.selectbox(
        "Groq Text Model",
        options=[
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "gemma2-9b-it",
        ],
        index=0,
        help="Used for refining ideas and writing captions.",
    )

    vision_model_choice = st.selectbox(
        "Groq Vision Model (for photo mode)",
        options=[
            "meta-llama/llama-4-scout-17b-16e-instruct",
            "meta-llama/llama-4-maverick-17b-128e-instruct",
        ],
        index=0,
        help="Used only when you upload a photo instead of typing text.",
    )

    tone = st.selectbox(
        "Caption Tone",
        options=["Fun & Playful", "Professional", "Inspirational", "Witty/Sarcastic", "Minimal & Aesthetic"],
        index=0,
    )

    st.markdown("---")
    st.caption(
        "This app uses chained AI agents:\n\n"
        "0️⃣ **Vision Agent** — (photo mode) describes your uploaded image.\n\n"
        "1️⃣ **Prompt Agent** — expands the idea into a detailed creative brief.\n\n"
        "2️⃣ **Caption Agent** — writes 3 caption options from that brief."
    )


# --------------------------------------------------------------------------
# Agent 0: Image Vision Agent (only used when the user uploads a photo)
# --------------------------------------------------------------------------
def describe_image_agent(client: Groq, vision_model: str, image_bytes: bytes, mime_type: str) -> str:
    """
    Sends the uploaded image to a Groq vision-capable model and returns a
    detailed textual description that downstream agents can use as their
    'user input' in place of typed text.
    """
    b64_image = base64.b64encode(image_bytes).decode("utf-8")
    data_url = f"data:{mime_type};base64,{b64_image}"

    system_prompt = (
        "You are an expert visual analyst. Look at the image and describe, in "
        "one detailed paragraph, the subject, setting, mood, colors, and any "
        "notable action or emotion visible. Write it as plain descriptive text "
        "only, with no preamble or labels — this description will be used to "
        "write social media captions."
    )

    response = client.chat.completions.create(
        model=vision_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Describe this photo in detail."},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            },
        ],
        temperature=0.6,
        max_tokens=300,
    )

    return response.choices[0].message.content.strip()


# --------------------------------------------------------------------------
# Agent 1: Prompt Refiner
# --------------------------------------------------------------------------
def refine_prompt_agent(client: Groq, model: str, user_input: str, tone: str) -> str:
    """
    Takes the user's raw input (typed idea or image description) and expands
    it into a highly descriptive creative brief for the second agent.
    """
    system_prompt = (
        "You are a creative strategist AI. Your job is to take a short, rough "
        "idea and expand it into a single, vivid, descriptive paragraph (the "
        "'creative brief'). This brief should capture the mood, setting, "
        "subject, and emotional angle implied by the input, so that another "
        "AI can use it to write social media captions. Do not write captions "
        "yourself — only output the expanded, descriptive brief as plain "
        "text, with no preamble, labels, or extra commentary."
    )

    user_prompt = (
        f"Input: \"{user_input}\"\n"
        f"Desired tone: {tone}\n\n"
        "Expand this into a rich, descriptive creative brief (3-5 sentences)."
    )

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.8,
        max_tokens=300,
    )

    return response.choices[0].message.content.strip()


# --------------------------------------------------------------------------
# Agent 2: Caption Writer
# --------------------------------------------------------------------------
def generate_captions_agent(client: Groq, model: str, refined_prompt: str, tone: str) -> list:
    """
    Takes the refined creative brief and generates 3 distinct, engaging
    social media captions, each with relevant emojis.
    """
    system_prompt = (
        "You are an expert social media copywriter AI. Given a creative brief, "
        "you write short, scroll-stopping captions for platforms like "
        "Instagram/TikTok. Always include relevant emojis naturally woven into "
        "the text. Return EXACTLY 3 distinct captions, each on its own line, "
        "each prefixed with 'CAPTION_1:', 'CAPTION_2:', and 'CAPTION_3:' "
        "respectively. Do not add any other text, headers, or explanations."
    )

    user_prompt = (
        f"Creative brief: {refined_prompt}\n"
        f"Tone: {tone}\n\n"
        "Write 3 distinct, creative, engaging captions (with emojis) based on this brief. "
        "Vary the style across the three (e.g. one punchy/short, one storytelling, "
        "one question/CTA-driven)."
    )

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.9,
        max_tokens=400,
    )

    raw_text = response.choices[0].message.content.strip()

    # Parse out the three captions robustly
    captions = []
    for line in raw_text.split("\n"):
        line = line.strip()
        if not line:
            continue
        for prefix in ("CAPTION_1:", "CAPTION_2:", "CAPTION_3:"):
            if line.upper().startswith(prefix):
                captions.append(line[len(prefix):].strip())
                break
        else:
            if len(captions) < 3 and not line.upper().startswith("CAPTION"):
                captions.append(line)

    if len(captions) < 3:
        chunks = [c.strip() for c in raw_text.split("\n") if c.strip()]
        captions = chunks[:3] if len(chunks) >= 3 else captions + chunks

    return captions[:3]


# --------------------------------------------------------------------------
# Orchestrator: runs the agent chain in sequence
# --------------------------------------------------------------------------
def run_caption_pipeline(
    api_key: str,
    model: str,
    tone: str,
    user_input: str = "",
    image_bytes: bytes = None,
    mime_type: str = None,
    vision_model: str = None,
):
    client = Groq(api_key=api_key)

    if image_bytes is not None:
        with st.spinner("👁️ Agent 0: Looking at your photo..."):
            user_input = describe_image_agent(client, vision_model, image_bytes, mime_type)

    with st.spinner("🧠 Agent 1: Expanding your idea into a creative brief..."):
        refined_prompt = refine_prompt_agent(client, model, user_input, tone)

    with st.spinner("✍️ Agent 2: Writing 3 caption options..."):
        captions = generate_captions_agent(client, model, refined_prompt, tone)

    return user_input, refined_prompt, captions


# --------------------------------------------------------------------------
# Rendering helpers (use the external HTML templates loaded above)
# --------------------------------------------------------------------------
def render_caption_box(caption: str, index: int, variant: str):
    html = CAPTION_BOX_TEMPLATE.format(variant=variant, index=index, caption=caption)
    st.markdown(html, unsafe_allow_html=True)


def render_copy_button(text: str, key: str):
    safe_text = text.replace("`", "\\`").replace("\\", "\\\\").replace("</script>", "<\\/script>")
    html = COPY_BUTTON_TEMPLATE.format(key=key, safe_text=safe_text)
    st.components.v1.html(html, height=45)


# --------------------------------------------------------------------------
# Main App Layout
# --------------------------------------------------------------------------
st.markdown('<div class="kicker">AGENTIC PIPELINE // CAPTION GENERATOR</div>', unsafe_allow_html=True)
st.markdown('<div class="main-title">Caption Wire</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="subtitle">Chained AI agents turn your idea — typed or a photo — '
    'into scroll-stopping captions.</div>',
    unsafe_allow_html=True,
)

tab_text, tab_image = st.tabs(["📝 Describe it", "🖼️ Upload a photo"])

with tab_text:
    user_input = st.text_area(
        "Describe your post in 1-3 lines",
        placeholder="e.g. Sunset hike with friends, tired but happy, made it to the summit",
        height=100,
        key="text_input_box",
    )
    generate_text_clicked = st.button(
        "🚀 Generate Captions from Text", type="primary", use_container_width=True, key="gen_text_btn"
    )

with tab_image:
    uploaded_file = st.file_uploader(
        "Upload a photo to generate captions from",
        type=["png", "jpg", "jpeg", "webp"],
        key="image_uploader",
    )
    if uploaded_file is not None:
        st.image(uploaded_file, caption="Preview", use_container_width=True)
    generate_image_clicked = st.button(
        "🚀 Generate Captions from Photo", type="primary", use_container_width=True, key="gen_image_btn"
    )

generate_clicked = False
mode = None

if generate_text_clicked:
    generate_clicked = True
    mode = "text"
elif generate_image_clicked:
    generate_clicked = True
    mode = "image"

if generate_clicked:
    if not api_key:
        st.error("⚠️ Please add your Groq API Key (via .env, Streamlit Secrets, or the sidebar field).")
    elif mode == "text" and not user_input.strip():
        st.warning("✏️ Please enter a short description of your post first.")
    elif mode == "image" and uploaded_file is None:
        st.warning("🖼️ Please upload a photo first.")
    else:
        try:
            if mode == "image":
                image_bytes = uploaded_file.getvalue()
                mime_type = uploaded_file.type or "image/jpeg"
                effective_input, refined_prompt, captions = run_caption_pipeline(
                    api_key,
                    model_choice,
                    tone,
                    image_bytes=image_bytes,
                    mime_type=mime_type,
                    vision_model=vision_model_choice,
                )
            else:
                effective_input, refined_prompt, captions = run_caption_pipeline(
                    api_key,
                    model_choice,
                    tone,
                    user_input=user_input,
                )

            st.success("Done! Here are your captions 👇")

            if mode == "image":
                with st.expander("👁️ See what Agent 0 saw in your photo"):
                    st.write(effective_input)

            with st.expander("🔍 See the AI-generated creative brief (Agent 1 output)"):
                st.write(refined_prompt)

            st.markdown("### 📸 Your Caption Options")

            variants = ["success", "info", "warning"]
            for i, caption in enumerate(captions, start=1):
                variant = variants[(i - 1) % len(variants)]
                render_caption_box(caption, i, variant)
                render_copy_button(caption, key=f"cap{i}")

        except Exception as e:
            st.error(f"❌ Something went wrong while calling the Groq API:\n\n{e}")

st.markdown("---")
st.caption(
    "Built with Streamlit + Groq · Agentic pipeline: Vision ➜ Prompt Refiner ➜ Caption Writer"
)
