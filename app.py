import os
import re
import textwrap
from urllib.parse import urlparse

import streamlit as st
from dotenv import load_dotenv
from openai import OpenAI

# -------------------------------
# Page setup
# -------------------------------
st.set_page_config(page_title="WM TextGenius", page_icon="💬", layout="centered")
st.title("💬 WelcomeMat TextGenius")
st.caption("Generate concise, catchy messages for events and promos using our Welcomemat TextGenius")

# -------------------------------
# API key resolution
# -------------------------------
load_dotenv()
API_KEY = os.getenv("OPENAI_API_KEY", "")

if not API_KEY:
	st.warning("No `OPENAI_API_KEY` found in environment or `.env` file. Enter it to continue.")
	input_key = st.text_input("OpenAI API key", type="password")
	if input_key:
		API_KEY = input_key.strip()

if not API_KEY:
	st.stop()

# -------------------------------
# Session-state defaults
# (must be set BEFORE widgets)
# -------------------------------
defaults = {
	"event_type": "Independence Day",
	"allow_emoji": False,
	"description": (
		"Buy a $50 gift card and get 2 FREE Almost Everything Washes! "
		"Online only. Expires 12/5/23"
	),
	"link": "",
	"temperature": 0.7,
}
for k, v in defaults.items():
	if k not in st.session_state:
		st.session_state[k] = v

# -------------------------------
# Helpers
# -------------------------------
def is_valid_http_url(url: str) -> bool:
	if not url:
		return False
	try:
		p = urlparse(url.strip())
		return p.scheme in ("http", "https") and bool(p.netloc)
	except Exception:
		return False

# Light emoji stripper (covers common emoji blocks)
_EMOJI_RE = re.compile(
	"["                     # start char class
	"\U0001F300-\U0001F6FF" # Misc Symbols & Pictographs, Transport
	"\U0001F700-\U0001F77F" # Alchemical
	"\U0001F780-\U0001F7FF" # Geometric Extended
	"\U0001F800-\U0001F8FF" # Supplemental Arrows-C
	"\U0001F900-\U0001F9FF" # Supplemental Symbols & Pictographs
	"\U0001FA00-\U0001FAFF" # Symbols & Pictographs Extended-A
	"\U00002700-\U000027BF" # Dingbats
	"\U00002600-\U000026FF" # Misc symbols
	"\U0001F1E6-\U0001F1FF" # Flags
	"]+",
	flags=re.UNICODE,
)

def strip_emojis(s: str) -> str:
	return _EMOJI_RE.sub("", s)

def generate_event_sms(fields, api_key: str, temperature: float):
	allow_emoji = fields.get("emoji", False)
	link = fields.get("link", "").strip()
	valid_link = link if is_valid_http_url(link) else ""
	char_limit = 216 if valid_link else 241

	system_prompt = (
		"You are an expert marketing assistant that writes short, engaging SMS messages "
		"for special events and promotions. The output must be concise, catchy, and fit "
		f"within {char_limit} characters."
	)

	emoji_rule = (
		"Do NOT use ANY emoji characters in the message. The output must be strictly plain text."
		if not allow_emoji
		else "You may include tasteful and relevant emojis if they enhance the message."
	)

	user_prompt = f"""
		Event Type: {fields['event_type']}
		Description: {fields.get('description', '').strip()}
		Link: {valid_link or 'None'}

		Rules:
		- Keep message under {char_limit} characters (excluding the phrase "Stop to End.").
		- NEVER include the phrase "Stop to End." in the output.
		- Weave description naturally into the message.
		- If a link is provided above, include it exactly as given.
		- {emoji_rule}
		- Make the message engaging and event-appropriate.
		- Avoid filler words; every character matters.
	"""

	client = OpenAI(api_key=api_key)
	response = client.chat.completions.create(
		model="gpt-4o",
		messages=[
			{"role": "system", "content": system_prompt},
			{"role": "user", "content": user_prompt},
		],
		temperature=float(temperature),
		max_tokens=100,
	)

	msg = response.choices[0].message.content.strip()
	# Remove accidental compliance phrase duplication
	msg = msg.replace(" Stop to End.", "").replace("Stop to End.", "").strip()
	# Enforce no-emoji when unchecked
	if not allow_emoji:
		msg = strip_emojis(msg).strip()
	return msg, valid_link, char_limit

# -------------------------------
# Inputs (key-only widgets)
# -------------------------------
st.subheader("User Intentions")
col1, col2 = st.columns([2, 1])
with col1:
	st.text_input("Event Type", key="event_type")
with col2:
	st.checkbox(
		"Allow Emojis",
		key="allow_emoji",
		help="If checked, the model may include tasteful emojis.",
	)

st.text_area("Description", key="description", height=120)

st.text_input(
	"Provide Link (optional)",
	key="link",
	help="If provided and valid, it will be included exactly and reduce the character limit.",
)

if st.session_state["link"]:
	if is_valid_http_url(st.session_state["link"]):
		st.success("✅ Valid link detected.")
	else:
		st.warning("⚠️ The link you entered is not a valid http/https URL. It will be ignored.")

# -------------------------------
# Generate
# -------------------------------
st.subheader("TextGenius Response")
disabled = not st.session_state["event_type"] or not st.session_state["description"]
if st.button("Generate Message", type="primary", disabled=disabled):
	try:
		fields = {
			"event_type": st.session_state["event_type"],
			"emoji": st.session_state["allow_emoji"],
			"description": st.session_state["description"],
			"link": st.session_state["link"],
		}
		msg, valid_link, char_limit = generate_event_sms(
			fields, API_KEY, st.session_state["temperature"]
		)
		wrapped = textwrap.fill(msg, width=60)
		st.success("TextGenius has generated the following SMS")
		st.code(wrapped, language="text")
		st.write(f"**Character count (model output only):** {len(msg)}")
		st.caption(
			f"Character limit used: {char_limit} "
			f"({'reduced due to link' if valid_link else 'no link detected'})"
		)
		if valid_link:
			st.caption(f"Link included: {valid_link}")
	except Exception as e:
		st.error(f"Error: {e}")

st.divider()
st.caption(
	"WELCOMEMAT TextGenius (c) 2025 · "
)
