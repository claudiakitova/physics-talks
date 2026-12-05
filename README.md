# PhysicsTalks

A chatbot that answers condensed matter physics questions from a library of about 40 scientific papers and books.

Ask something like "What drives orbital ordering in KCuF3?" and it finds the relevant passages in the papers and answers from them.

<a href="https://physics-talks.streamlit.app/"><img src="https://img.shields.io/badge/Open_in_Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" alt="Open in Streamlit" width="170"></a>

## The library

The PDFs in [data/](data/) cover:

- Orbital ordering and the Jahn-Teller effect (KCuF3, K2CuF4, and related fluorides)
- Multiferroics and magnetoelectrics
- Transition-metal oxides and strongly correlated electrons
- Soft magnetic materials and oxide spintronics
- Superconductor-insulator transitions, time crystals, and phase transformations

## How it works

1. The papers are split into passages and indexed for search with a small free model that runs inside the app. The index is stored as a release download, so the app starts in seconds.
2. For each question, the app finds the most relevant passages.
3. The AI service chosen in the sidebar writes the answer from those passages and remembers the conversation. It can be Google Gemini, Mistral, Groq, or Amazon's Ergo through Hugging Face, whichever have a key in the app's secrets.

The interface is built with Streamlit's chat elements.

## Run it yourself

1. Get an API key from at least one service: [Gemini](https://aistudio.google.com/apikey) or [Groq](https://console.groq.com/keys) (both free), [Mistral](https://console.mistral.ai/api-keys) (prepaid credits from January 1, 2027), or [Hugging Face](https://huggingface.co/settings/tokens) for Amazon's Ergo (paid from your Hugging Face credits).
2. Install the requirements:
   ```
   pip install -r requirements.txt
   ```
3. Create `.streamlit/secrets.toml` with the keys you have. Each service with a key shows up in the sidebar:
   ```
   gemini_key = "..."
   mistral_key = "..."
   groq_key = "..."
   hf_key = "..."
   ```
4. Start the app:
   ```
   streamlit run streamlit_app.py
   ```

After adding or removing papers in `data/`, rebuild the index with `python build_index.py`.

## New papers

On the 1st and 15th of each month, a GitHub Action searches [OpenAlex](https://openalex.org) for new open-access papers on the library's topics (orbital ordering, Jahn-Teller, multiferroics, magnetoelectrics, transition-metal oxides, density-matrix and Landau theories of orbital order, the isotropic magnetic phase, orbital order in spinels, spin-orbit coupling with Jahn-Teller physics) and opens a pull request with the PDFs. Only papers under open licenses (CC BY, CC BY-SA, CC0, public domain) are added. It also checks for new papers citing a short list of watched papers (Gurin et al. 1989, Jirák 1992, Izyumov and Syromyatnikov 1998, the Borlakov papers, Shiotani et al. 2024); citing papers that aren't openly licensed are listed with a link in [data/watchlist.json](data/watchlist.json). Merging the pull request adds them to the library, and the search index rebuilds automatically. Every added paper is listed in [data/papers.json](data/papers.json).

Streamlit Community Cloud puts apps to sleep when nobody visits. Another GitHub Action opens the app every 4 hours so it stays awake.

## Tools

Python, Streamlit, LlamaIndex, Google Gemini, Mistral, Groq, Amazon Ergo via Hugging Face, FastEmbed
