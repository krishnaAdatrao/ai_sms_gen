import os
import textwrap
from urllib.parse import urlparse

import streamlit as st
from dotenv import load_dotenv
from openai import OpenAI

# Load API key from .env or environment
load_dotenv()
API_KEY = os.getenv("OPENAI_API_KEY", "")

st.set_page_config(page_title="Event SMS Generator", page_icon="💬", layout="centered")
st.title("💬 Event SMS Generator")
st.caption("Generate concise, catchy SMS copy for events and promos — with strict character limits.")

# If API key not found, ask user for it
if not API_KEY:
	st.warning("No `OPENAI_API_KEY` found in environment or `.env` file. Please enter your key below.")
	input_key = st.text_input("Enter your OpenAI API key", type="password")
	if input_key:
		API_KEY = input_key.strip()

# If still no key, stop app
if not API_KEY:
	st.stop()

# ---- Helpers ----
def is_valid_http_url(url: str) -> bool:
	if not url:
		return False
	try:
		parsed = urlparse(url.strip())
		return parsed.scheme in ("http", "https") and bool(parsed.netloc)
	except Exception:
		return False

def generate_event_sms(fields, api_key: str) -> str:
	allow_emoji = fields.get('emoji', False)
	link = fields.get('link', '').strip()

	# Validate link
	valid_link = link if is_valid_http_url(link) else ""

	# Determine character limit based on link presence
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
			{"role": "user", "content": user_prompt}
		],
		temperature=0.7,
		max_tokens=100
	)

	msg = response.choices[0].message.content.strip()
	# Remove accidental compliance phrase duplication
	msg = msg.replace(" Stop to End.", "").replace("Stop to End.", "").strip()
	return msg, valid_link, char_limit

# ---- Inputs ----
st.subheader("1) Message Inputs")

col1, col2 = st.columns([2, 1])
with col1:
	event_type = st.text_input("Event Type", value="Independence Day")
with col2:
	allow_emoji = st.checkbox("Allow Emojis", value=False, help="If checked, the model may include tasteful emojis.")

description = st.text_area(
	"Description",
	value="Buy a $50 gift card and get 2 FREE Almost Everything Washes! Online only. Expires 12/5/23",
	height=120
)

link = st.text_input(
	"Optional Link (http/https)",
	value="",
	help="If provided and valid, it will be included exactly and reduce the character limit."
)

if link:
	if is_valid_http_url(link):
		st.success("✅ Valid link detected.")
	else:
		st.warning("⚠️ The link you entered is not a valid http/https URL. It will be ignored.")

# ---- Generate ----
st.subheader("2) Generate")
disabled = not event_type or not description
if st.button("Generate SMS", type="primary", disabled=disabled):
	try:
		fields = {
			"event_type": event_type,
			"emoji": allow_emoji,
			"description": description,
			"link": link
		}
		msg, valid_link, char_limit = generate_event_sms(fields, API_KEY)

		wrapped = textwrap.fill(msg, width=60)
		st.success("Generated SMS (model output only):")
		st.code(wrapped, language="text")

		st.write(f"**Character count (model output only):** {len(msg)}")
		st.caption(f"Character limit used: {char_limit} ({'reduced due to link' if valid_link else 'no link detected'})")

		if valid_link:
			st.caption(f"Link included: {valid_link}")
	except Exception as e:
		st.error(f"Error: {e}")

# ---- Example Test ----
st.divider()
st.subheader("3) Quick Test (your provided example)")
if st.button("Run Example Input"):
	try:
		example_fields = {
			"event_type": "Independence Day",
			"emoji": False,
			"description": "Buy a $50 gift card and get 2 FREE Almost Everything Washes! Online only. Expires 12/5/23",
			"link": ""
		}
		msg, valid_link, char_limit = generate_event_sms(example_fields, API_KEY)
		wrapped = textwrap.fill(msg, width=60)
		st.code(wrapped, language="text")
		st.write(f"**Length:** {len(msg)}")
		st.caption(f"Character limit used: {char_limit}")
	except Exception as e:
		st.error(f"Error: {e}")

st.divider()
st.caption("Note: The app NEVER includes the phrase 'Stop to End.' in the model output. If needed, append it later in your sender.")
