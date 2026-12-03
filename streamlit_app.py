import io
import shutil
import urllib.request
import zipfile
from pathlib import Path

import streamlit as st
from llama_index.core import Settings, StorageContext, load_index_from_storage
from llama_index.llms.google_genai import GoogleGenAI
from llama_index.llms.openai_like import OpenAILike

from local_embedding import LocalEmbedding

st.set_page_config(page_title="PhysicsTalks", page_icon="⚛️", layout="centered")

BOT, USER = "⚛️", "🧑‍🔬"
GREETING = "Ask me anything about the papers in the library."
EXAMPLES = [
    "What drives orbital ordering in KCuF3?",
    "Why are multiferroics so rare?",
    "Explain the Jahn-Teller effect simply",
    "What is a time crystal?",
]
TOPICS = [
    "Orbital ordering and the Jahn-Teller effect",
    "Multiferroics and magnetoelectrics",
    "Transition-metal oxides and correlated electrons",
    "Soft magnets and oxide spintronics",
    "Superconductor-insulator transitions",
    "Time crystals and phase transformations",
]
SYSTEM_PROMPT = (
    "You are an expert in condensed matter physics. Answer questions using the papers "
    "in the library. Be technical, precise, and based on facts. Get straight to the "
    "answer: don't greet the user and don't talk about your 'context' or 'documents'. "
    "When useful, mention which paper a point comes from. Use LaTeX between $ signs for "
    "formulas. If the papers don't cover something, say so instead of guessing."
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 2.5rem; max-width: 760px;}
    .subtitle {color: #9AA4B8; font-size: 1.05rem; margin-top: -0.8rem; margin-bottom: 1.5rem;}
    div[data-testid="stButton"] button {
        width: 100%; text-align: left; border-radius: 12px;
        border: 1px solid #26304A; background: #151C30;
    }
    div[data-testid="stButton"] button:hover {border-color: #4FC3F7; color: #4FC3F7;}
    .source {color: #9AA4B8; font-size: 0.9rem; line-height: 1.6;}
    </style>
    """,
    unsafe_allow_html=True,
)

# The AI services that can write the answers, with the same models as ask-your-db. A service
# shows up in the sidebar only when its key is in the app's secrets. Mistral, Groq and the
# Hugging Face router (which runs Amazon's Ergo) take OpenAI-style requests.
SERVICES = {
    "Gemini": {"secret": "gemini_key",
               "models": ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.5-flash-lite"]},
    "Mistral": {"secret": "mistral_key", "url": "https://api.mistral.ai/v1",
                "models": ["mistral-large-latest", "mistral-medium-latest", "mistral-small-latest"]},
    "Groq": {"secret": "groq_key", "url": "https://api.groq.com/openai/v1",
             "models": ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]},
    "Hugging Face": {"secret": "hf_key", "url": "https://router.huggingface.co/v1",
                     "models": ["Amazon-FMR/Ergo"]},
}


def secret(name):
    try:
        return st.secrets[name]
    except Exception:  # no secrets file, or this key is missing
        return None


# An older setting: gemini_model in the secrets puts that model first in Gemini's list.
if secret("gemini_model") and secret("gemini_model") not in SERVICES["Gemini"]["models"]:
    SERVICES["Gemini"]["models"].insert(0, secret("gemini_model"))
available = [name for name, service in SERVICES.items() if secret(service["secret"])]


def explain(service, error):
    """Turns a failed request into one sentence: 401 wrong key, 402 no credits, 429 limit, 5xx busy."""
    name = "Amazon Ergo" if service == "Hugging Face" else service
    text = str(error)
    code = getattr(error, "status_code", None) or getattr(error, "code", None)
    if code in (401, 403) or "401" in text or "api key" in text.lower():
        return f"The {service} key in the app's secrets didn't work."
    if code == 402 or "402" in text:
        return f"{name} isn't available right now: the {service} account is out of credits. Choose another AI service in the sidebar."
    if code == 429 or "429" in text:
        return f"{name} reached its limit. Wait a minute, or choose another AI service in the sidebar."
    return f"{name} couldn't answer right now. Try again, or choose another AI service in the sidebar."


def make_llm(service, model):
    key = secret(SERVICES[service]["secret"])
    if service == "Gemini":
        return GoogleGenAI(model=model, api_key=key, temperature=0.3)
    return OpenAILike(model=model, api_base=SERVICES[service]["url"], api_key=key, temperature=0.3,
                      is_chat_model=True, context_window=128000)


def paper_name(file_name):
    return file_name.removesuffix(".pdf").replace("_", " ")


def source_list(nodes):
    seen, lines = set(), []
    for node in nodes:
        name = paper_name(node.metadata.get("file_name", "Unknown"))
        page = node.metadata.get("page_label")
        key = (name, page)
        if key not in seen:
            seen.add(key)
            lines.append(f"{name}, p. {page}" if page else name)
    return lines


def show_message(message):
    with st.chat_message(message["role"], avatar=BOT if message["role"] == "assistant" else USER):
        st.markdown(message["content"])
        if message.get("sources"):
            with st.expander(f"Sources ({len(message['sources'])})"):
                st.markdown(
                    "<div class='source'>" + "<br>".join(message["sources"]) + "</div>",
                    unsafe_allow_html=True,
                )


def reset_chat():
    st.session_state.messages = [{"role": "assistant", "content": GREETING}]
    st.session_state.pop("chat_engine", None)


with st.sidebar:
    st.markdown("### ⚛️ PhysicsTalks")
    paper_count = len(list(Path("data").glob("*.pdf")))
    st.caption(f"Answers come from {paper_count} papers and books on condensed matter physics.")
    st.markdown("**In the library**")
    st.markdown("\n".join(f"- {t}" for t in TOPICS))
    if available:
        service = st.selectbox("AI service", available, on_change=reset_chat,
                               format_func=lambda s: "Amazon Ergo" if s == "Hugging Face" else s)
        model = st.selectbox("Model", SERVICES[service]["models"], key=f"model_{service}", on_change=reset_chat)
    st.button("New chat", on_click=reset_chat, use_container_width=True)

st.title("PhysicsTalks")
st.markdown(
    "<div class='subtitle'>A research assistant for condensed matter physics, "
    "answering from a library of scientific papers.</div>",
    unsafe_allow_html=True,
)

if not available:
    st.error("Add an API key to the app's secrets: `gemini_key`, `mistral_key`, `groq_key` or `hf_key`.")
    st.stop()

Settings.llm = make_llm(service, model)


INDEX_URL = "https://github.com/claudiakitova/physics-talks/releases/download/index/storage.zip"
STORAGE = Path("storage")


def wanted_version():
    path = Path("index_version.txt")
    return path.read_text().strip() if path.exists() else None


def fetch_index(version):
    """Download the search index from the release unless the right version is already here."""
    have = (STORAGE / "VERSION").read_text().strip() if (STORAGE / "VERSION").exists() else None
    if (STORAGE / "docstore.json").exists() and (version is None or have == version):
        return
    with urllib.request.urlopen(INDEX_URL, timeout=300) as response:
        archive = response.read()
    shutil.rmtree(STORAGE, ignore_errors=True)
    zipfile.ZipFile(io.BytesIO(archive)).extractall(STORAGE)


@st.cache_resource(show_spinner=False)
def load_index(version):
    with st.spinner("Loading the library..."):
        fetch_index(version)
        Settings.embed_model = LocalEmbedding()
        return load_index_from_storage(StorageContext.from_defaults(persist_dir=str(STORAGE)))


index = load_index(wanted_version())

if "messages" not in st.session_state:
    reset_chat()
if "chat_engine" not in st.session_state:
    st.session_state.chat_engine = index.as_chat_engine(
        chat_mode="condense_plus_context", system_prompt=SYSTEM_PROMPT, llm=Settings.llm
    )

for message in st.session_state.messages:
    show_message(message)

prompt = None
if len(st.session_state.messages) == 1:
    cols = st.columns(2)
    for i, example in enumerate(EXAMPLES):
        if cols[i % 2].button(example, key=f"example_{i}"):
            prompt = example

typed = st.chat_input("Ask a physics question")
prompt = typed or prompt

if prompt:
    user_message = {"role": "user", "content": prompt}
    st.session_state.messages.append(user_message)
    show_message(user_message)
    with st.chat_message("assistant", avatar=BOT):
        with st.spinner("Searching the papers..."):
            try:
                response = st.session_state.chat_engine.chat(prompt)
            except Exception as error:  # bad key, no credits, limit reached, service down
                st.session_state.messages.pop()  # forget the question so it can be asked again
                st.session_state.pop("chat_engine", None)
                st.error(explain(service, error))
                st.stop()
    answer = {
        "role": "assistant",
        "content": response.response,
        "sources": source_list(response.source_nodes),
    }
    st.session_state.messages.append(answer)
    st.rerun()
