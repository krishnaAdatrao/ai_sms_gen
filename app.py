import os
import re
import textwrap
from urllib.parse import urlparse
from datetime import datetime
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
	# interactive editor state (not widget keys)
	"editable_text": "",         # user-editable draft containing {{LINK}} when a valid link exists
	"final_text": "",            # resolved output ({{LINK}} -> actual link)
	"original_model_text": "",   # exact model output (for reference/copy)
	"last_generated_had_link": False,
}
for k, v in defaults.items():
	if k not in st.session_state:
		st.session_state[k] = v

# Fixed model temperature (no slider in UI)
DEFAULT_TEMPERATURE = 0.7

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
	"["
	"\U0001F300-\U0001F6FF"  # Misc Symbols & Pictographs, Transport
	"\U0001F700-\U0001F77F"  # Alchemical
	"\U0001F780-\U0001F7FF"  # Geometric Extended
	"\U0001F800-\U0001F8FF"  # Supplemental Arrows-C
	"\U0001F900-\U0001F9FF"  # Supplemental Symbols & Pictographs
	"\U0001FA00-\U0001FAFF"  # Symbols & Pictographs Extended-A
	"\U00002700-\U000027BF"  # Dingbats
	"\U00002600-\U000026FF"  # Misc symbols
	"\U0001F1E6-\U0001F1FF"  # Flags
	"]+",
	flags=re.UNICODE,
)

def strip_emojis(s: str) -> str:
	return _EMOJI_RE.sub("", s)

# --- Protected-link editing helpers ---
LINK_TOKEN = "{{LINK}}"

def to_editable_text(msg: str, link: str) -> str:
	"""
	Return text users edit:
	- If a valid link is present and included in the model message, replace it with {{LINK}}
	- If a valid link is present but absent from the model message, append a token at the end
	- If no valid link, return the message as-is
	"""
	if link:
		if link in msg:
			return msg.replace(link, LINK_TOKEN)
		return (msg.rstrip() + " " + LINK_TOKEN).strip()
	return msg

def finalize_text(edited: str, link: str) -> str:
	"""Substitute token back to the real link for the final SMS."""
	return edited.replace(LINK_TOKEN, link) if link else edited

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
	# Enforce no-emoji when unchecked (strip + remove ZWJ/VS-16 remnants)
	if not allow_emoji:
		msg = strip_emojis(msg)
		msg = msg.replace("\u200d", "").replace("\ufe0f", "").strip()  # ZWJ, VS-16
	return msg, valid_link, char_limit

def render_phone_preview(message: str):
	"""
	HTML/CSS phone mockup that updates live with the message.
	PREVIEW-ONLY behavior: append 'STOP to end.' to the bubble if it's not already present.
	"""
	# Append STOP to end. for preview only (case-insensitive check to avoid duplicates)
	preview_text = message.strip()
	if "stop to end." not in preview_text.lower():
		# put it on its own line for readability
		preview_text = f"{preview_text}\nSTOP to end."

	now = datetime.now()
	time_str = now.strftime("%I:%M").lstrip("0")
	date_str = now.strftime("%A, %B %d").replace(" 0", " ")

	def html_escape(s: str) -> str:
		return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

	msg_html = "<br>".join(html_escape(line) for line in preview_text.splitlines())

	phone_css = """
	<style>
	.phone-wrap { display:flex; justify-content:center; }
	.phone {
		width: 340px; height: 680px; background: #ffffff;
		border-radius: 26px; box-shadow: 0 16px 35px rgba(0,0,0,0.15);
		position: relative; padding: 18px; border: 1px solid #eee;
	}
	.notch {
		position:absolute; top:10px; left:50%; transform:translateX(-50%);
		width: 160px; height: 22px; background:#ddd; border-radius: 12px;
	}
	.screen {
		position:absolute; top:40px; bottom:18px; left:18px; right:18px;
		background: #f8fbff; border-radius: 18px; overflow:hidden;
		display:flex; flex-direction:column;
	}
	.status { text-align:center; padding:18px 12px 8px; color:#0e4e84; }
	.status .time { font-size:56px; font-weight:700; line-height:1; }
	.status .date { font-size:18px; margin-top:6px; }
	.bubble-wrap { padding: 22px; }
	.bubble {
		display:inline-block; background:#0b86b5; color:#fff;
		border-radius: 22px; padding: 16px 18px; max-width: 86%;
		box-shadow: 0 8px 18px rgba(11,134,181,0.35);
		font-size:16px; line-height:1.25;
		word-wrap:break-word; white-space:pre-wrap;
	}
	</style>
	"""
	phone_html = f"""
	<div class="phone-wrap">
	  <div class="phone">
		<div class="notch"></div>
		<div class="screen">
		  <div class="status">
			<div class="time">{time_str}</div>
			<div class="date">{date_str}</div>
		  </div>
		  <div class="bubble-wrap">
			<div class="bubble">{msg_html}</div>
		  </div>
		</div>
	  </div>
	</div>
	"""

	st.markdown(phone_css + phone_html, unsafe_allow_html=True)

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
	"Link (Optional - short links recommended)",
	key="link",
	help="If provided and valid, it will be included exactly and reduce the character limit.",
)

# IMPORTANT: don't mutate st.session_state['link'] after widget creation.
sanitized_link = st.session_state.get("link", "").strip()

if sanitized_link:
	if is_valid_http_url(sanitized_link):
		st.success("✅ Valid link detected.")
	else:
		st.warning("⚠️ The link you entered is not a valid http/https URL. It will be ignored.")

# -------------------------------
# Generate + Strict Protected-Link Editor + Live Preview
# -------------------------------
st.subheader("TextGenius Response")
disabled = not st.session_state["event_type"] or not st.session_state["description"]

if st.button("Generate Message", type="primary", disabled=disabled):
	try:
		fields = {
			"event_type": st.session_state["event_type"],
			"emoji": st.session_state["allow_emoji"],
			"description": st.session_state["description"],
			"link": sanitized_link,
		}
		msg, valid_link, char_limit = generate_event_sms(
			fields, API_KEY, DEFAULT_TEMPERATURE
		)

		# Prepare states
		editable = to_editable_text(msg, valid_link)
		st.session_state["editable_text"] = editable
		st.session_state["original_model_text"] = msg
		st.session_state["final_text"] = finalize_text(editable, valid_link)
		st.session_state["last_generated_had_link"] = bool(valid_link)

	except Exception as e:
		st.error(f"Error: {e}")

# Show LEFT (reference + editor) | RIGHT (phone) once we have a draft
if st.session_state.get("editable_text"):
	valid_link_present_now = is_valid_http_url(sanitized_link)
	char_limit = 216 if valid_link_present_now else 241

	st.markdown("#### Customize your message")

	# Global CSS to make the AI reference box wrap and scroll only vertically
	st.markdown(
		"""
		<style>
		/* Apply to all code blocks used for read-only reference */
		.stCode pre, .stCode code {
			white-space: pre-wrap !important;   /* wrap long lines */
			word-break: break-word !important;  /* break long words if needed */
			overflow-x: hidden !important;      /* disable horizontal scroll */
		}
		.stCode pre {
			max-height: 220px;                  /* fixed height for reference box */
			overflow-y: auto;                   /* vertical scroll if needed */
		}
		</style>
		""",
		unsafe_allow_html=True,
	)

	# Two-column layout: LEFT (AI ref + editor) / RIGHT (phone)
	left, right = st.columns([1, 1])

	with left:
		# --- AI-generated reference (TOP of left), copy icon retained ---
		st.caption("TextGenius Generated Message")
		st.code(textwrap.fill(st.session_state["original_model_text"], width=60), language="text")

		# Strict token guidance (only if link present)
		# if valid_link_present_now:
		# 	st.markdown(
		# 		"- **Strict mode**: Move the link by moving the token "
		# 		f"**{LINK_TOKEN}** anywhere in the text. Keep exactly **one** token."
		# 	)

		# --- Editable textarea (BOTTOM of left) ---
		edited = st.text_area(
			"Customize your message:",
			value=st.session_state["editable_text"],
			height=180,
			key="editable_text_box",
		)

		# STRICT MODE ENFORCEMENT (only when a valid link exists)
		if valid_link_present_now:
			if LINK_TOKEN not in edited:
				st.error(
					f"The protected link token {LINK_TOKEN} is missing. "
					f"Please place {LINK_TOKEN} where you want the link."
				)
				st.stop()
			if edited.count(LINK_TOKEN) > 1:
				st.error(f"Multiple {LINK_TOKEN} tokens found. Please keep exactly one.")
				st.stop()

		# Update final text -> affects phone preview (but not character calc with STOP line)
		final_text = finalize_text(edited, sanitized_link if valid_link_present_now else "")
		st.session_state["final_text"] = final_text

		# Character counter (does NOT include 'STOP to end.' which is preview-only)
		char_count = len(final_text)
		st.write(f"**Characters Count:** {char_count}")
		st.caption(
			f"Character Limitation: {char_limit} "
			f"({'reduced due to link' if valid_link_present_now else 'no link detected'})"
		)

	with right:
		# Phone preview shows final message + 'STOP to end.' (preview-only)
		render_phone_preview(st.session_state["final_text"])

st.divider()
st.caption("WELCOMEMAT TextGenius (c) 2025 ·")
