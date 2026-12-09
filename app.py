import os

import streamlit as st
from docx import Document
from groq import Groq
from pypdf import PdfReader

st.set_page_config(page_title="Resume Assistant", page_icon="📄", layout="wide")

# Model names change over time. Check https://console.groq.com/docs/models
MODELS = ["llama-3.3-70b-versatile", "openai/gpt-oss-120b", "llama-3.1-8b-instant"]
MAX_CHARS = 12000  # keeps requests inside Groq's token limits

SYSTEM = (
    "You are a senior recruiter and resume coach. Be specific, honest and practical. "
    "Never invent experience, employers, dates or numbers. If a detail is missing, "
    "tell the candidate what to add. Reply in Markdown."
)

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
html, body, .stApp, button, input, textarea { font-family: 'Plus Jakarta Sans', sans-serif; }
#MainMenu, footer { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; }
.stApp { background: #F4F6FB; }
.block-container { padding-top: 2rem; max-width: 1150px; }

.hero {
    background: linear-gradient(120deg, #0B1B3A 0%, #1B3FA0 55%, #2F6BFF 100%);
    border-radius: 20px; padding: 2.2rem 2.4rem; margin-bottom: 1.6rem;
}
.hero h1 { color: #fff !important; font-size: 2.3rem; font-weight: 800;
           letter-spacing: -0.02em; margin: 0 0 .4rem; padding: 0; }
.hero p { color: #D6E2FF !important; font-size: 1.05rem; margin: 0; max-width: 38rem; }

h3 { color: #0B1B3A; font-weight: 700; }
.stTextArea textarea, .stTextInput input { border-radius: 12px; }
[data-testid="stFileUploader"] section { border-radius: 12px; background: #fff; }

.stButton > button[kind="primary"] {
    background: linear-gradient(120deg, #1B3FA0, #2F6BFF); color: #fff; border: 0;
    border-radius: 12px; padding: .6rem 1.5rem; font-weight: 700;
    box-shadow: 0 6px 18px rgba(47, 107, 255, .25);
}
.stButton > button[kind="primary"]:hover { filter: brightness(1.08); }
.stDownloadButton > button { border-radius: 12px; font-weight: 600; }

.stTabs [data-baseweb="tab-list"] { gap: .5rem; }
.stTabs [data-baseweb="tab"] { background: #fff; border-radius: 10px; padding: .5rem 1.1rem; font-weight: 600; }
.stTabs [aria-selected="true"] { background: #E3ECFF; color: #1B3FA0; }
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display: none; }

[data-testid="stSidebar"] { background: #fff; border-right: 1px solid #E3E8F2; }
"""


def server_key():
    """Key from Streamlit secrets or an environment variable."""
    try:
        key = st.secrets["GROQ_API_KEY"]
    except Exception:
        key = None
    return key or os.getenv("GROQ_API_KEY")


def extract_text(file) -> str:
    name = file.name.lower()
    try:
        if name.endswith(".pdf"):
            return "\n".join(p.extract_text() or "" for p in PdfReader(file).pages)
        if name.endswith(".docx"):
            return "\n".join(p.text for p in Document(file).paragraphs)
        return file.getvalue().decode("utf-8", errors="ignore")
    except Exception as e:
        st.error(f"Could not read {file.name}: {e}")
        return ""


st.markdown("<style>" + CSS + "</style>", unsafe_allow_html=True)

# ---------- Sidebar ----------
with st.sidebar:
    st.header("Settings")
    model = st.selectbox("Model", MODELS)
    temperature = st.slider("Creativity", 0.0, 1.0, 0.4, 0.1)
    key_from_server = server_key()
    if not key_from_server:
        st.text_input("Groq API key", type="password", key="manual_key",
                      help="Create one at console.groq.com/keys")
    api_key = key_from_server or st.session_state.get("manual_key", "")
    st.caption("Your resume text is sent to Groq to generate each result.")


def stream(prompt):
    client = Groq(api_key=api_key)
    resp = client.chat.completions.create(
        model=model,
        temperature=temperature,
        max_tokens=2500,
        stream=True,
        messages=[{"role": "system", "content": SYSTEM},
                  {"role": "user", "content": prompt}],
    )
    for chunk in resp:
        if chunk.choices and chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content


def task(slot, label, prompt, needs_job=False):
    clicked = st.button(label, type="primary", key=f"run_{slot}")
    out = st.container()
    if clicked:
        if not resume.strip():
            out.warning("Add your resume first: upload a file or paste the text.")
        elif needs_job and not job.strip():
            out.warning("Add the job description first.")
        elif not api_key:
            out.error("Add your Groq API key in the sidebar.")
        else:
            try:
                with out:
                    st.session_state[slot] = st.write_stream(stream(prompt))
            except Exception as e:
                out.error(f"Groq request failed: {e}")
    elif slot in st.session_state:
        out.markdown(st.session_state[slot])
    if slot in st.session_state:
        st.download_button("Download as Markdown", st.session_state[slot],
                           file_name=f"{slot}.md", key=f"dl_{slot}")


# ---------- Header ----------
st.markdown(
    '<div class="hero"><h1>Resume Assistant</h1>'
    "<p>Review your resume, tailor it to a job, write the cover letter "
    "and practise the interview.</p></div>",
    unsafe_allow_html=True,
)

# ---------- Inputs ----------
left, right = st.columns(2, gap="large")
with left:
    st.subheader("Your resume")
    upload = st.file_uploader("Upload PDF, DOCX or TXT", type=["pdf", "docx", "txt"])
    pasted = st.text_area("Or paste the text", height=200, placeholder="Paste your resume here")
    resume = (extract_text(upload) if upload else pasted)[:MAX_CHARS]
    if resume.strip():
        st.caption(f"{len(resume.split())} words loaded")
with right:
    st.subheader("Target job")
    job_title = st.text_input("Job title", placeholder="Data Analyst")
    job = st.text_area("Job description", height=270,
                       placeholder="Paste the job posting here")[:MAX_CHARS]

role = job_title.strip() or "the role in the job description"

# ---------- Tools ----------
t_review, t_tailor, t_cover, t_interview = st.tabs(
    ["Review", "Tailor to job", "Cover letter", "Interview prep"]
)

with t_review:
    st.write("Get a score, the fixes that matter most, and before/after rewrites.")
    task("review", "Review my resume", f"""Review this resume{" for a " + job_title + " role" if job_title.strip() else ""}.

Return Markdown with these sections:
## Score
A score out of 100 and one sentence on why.
## What works
## What to fix
Most important first.
## ATS check
Formatting and keyword risks for applicant tracking systems.
## Rewrite examples
Pick 3 weak bullets and show Before and After. Do not invent numbers; use placeholders like [X%] where a metric is needed.

Resume:
{resume}""")

with t_tailor:
    st.write("Match your resume to a job posting without making anything up.")
    task("tailor", "Tailor my resume", f"""Tailor this resume to the job description.

Return Markdown with these sections:
## Match summary
How well the resume fits, in 2-3 sentences.
## Keywords to add
Missing keywords from the job description and where they could truthfully go.
## Rewritten summary
3 lines.
## Rewritten bullets
Up to 8 bullets reworded for this job. Use only facts from the resume.
## Gaps
Requirements the resume does not show yet.

Job title: {role}

Job description:
{job}

Resume:
{resume}""", needs_job=True)

with t_cover:
    tone = st.selectbox("Tone", ["Professional", "Warm", "Confident", "Concise"])
    task("cover_letter", "Write my cover letter", f"""Write a cover letter for the {role} position.
Tone: {tone}. Length: 250-300 words. Use only facts from the resume. Open with a specific reason
for applying, not a cliche. End with a clear call to action. Leave [Hiring Manager] and [Company]
as placeholders if unknown.

Job description:
{job or "(not provided)"}

Resume:
{resume}""")

with t_interview:
    n = st.slider("Number of questions", 5, 12, 8)
    task("interview", "Prepare my interview", f"""Prepare me for an interview for {role}.
Give {n} likely questions, mixing behavioural, technical and role-specific ones.
For each question: why they ask it, and an answer outline built from my resume.
End with 3 smart questions I can ask the interviewer.

Job description:
{job or "(not provided)"}

Resume:
{resume}""")
