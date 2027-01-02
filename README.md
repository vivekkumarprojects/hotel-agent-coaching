# Hotel Agent Coaching

Listens to hotel call-centre calls, finds where the **agent** lost a chance to convert the call, and shows what they could say instead.

MBA (Business Analytics) final-year project, BITS Pilani WILP.

**Live dashboard:** https://hotel-agent-coaching.streamlit.app

## What it found in 54 acted hotel calls

- **Upselling is the biggest gap.** In 30 of the 33 calls where it could apply, something was missing. In 28, no sign was found of the agent suggesting a paid extra on their own.
- **Few agents ask what the guest wants.** In 30 of 34 calls, no question about preferences or budget was found.
- **Closing is uneven.** In 33 of 54 calls, the agent missed at least one of three steps: asking for the decision, repeating the details, or saying what happens next.
- **Most sales chances converted:** 44 of 50. With only 6 lost calls, this sample is too small to show which skills drive conversion.

## What it does

For each call, the tool checks whether the agent took specific actions, such as asking for the decision. They are grouped into seven skills, each marked Good, Partly, Missed or Not needed:

Understanding the need, Product knowledge, Handling objections, Upselling, Closing, Saving cancellations, and Listening and empathy.

**No quote, no credit:** an action only counts if the agent's exact words are found in the transcript. For each gap, the dashboard shows an example line the agent could use.

## How it works

`Call audio -> Whisper -> Llama 3.1 8B (Ollama) -> SQLite -> Streamlit`

| File | Job |
|---|---|
| `config.py` | Settings, read from `.env` |
| `src/load_data.py` | Gets the calls and agent IDs |
| `src/transcribe.py` | Audio to text, in speaker order |
| `src/score_agents.py` | Checks the agent's actions, one skill at a time |
| `src/patterns.py` | Finds exact phrases by code, such as a price or "anything else?" |
| `src/validate.py` | Checks that quotes are real and from the right speaker |
| `data/transcripts.jsonl` | Whisper's text of each call, so scoring can be rerun without transcribing. Delete it to transcribe from the audio again |
| `src/database.py` | Saves `results.db` and `agent_scores.csv` |
| `prompts/` | The AI instructions, the skills, and their phrase patterns |
| `dashboard/app.py`, `dashboard/queries.sql` | The dashboard and its SQL |

## Run it

- **Pipeline:** open `notebooks/run_in_colab.ipynb` in Google Colab with a T4 GPU. Run it step by step, or use `python main.py`.
- **Dashboard:** `pip install -r requirements.txt`, then `streamlit run dashboard/app.py`

Copy `.env.example` to `.env` to change settings. No API keys are needed.

## Limits

- The calls are acted, so the numbers are not findings about a real hotel.
- Each agent has one hotel call. A scorecard judges that call, not the person.
- "Converted" means the customer agreed to a booking, a paid upgrade or extra, or a credit or new date instead of cancelling. There is no real sales data, so this project cannot prove that better scores raise conversion.
- Three call outcomes were corrected after reading the calls. They are listed in `data/corrections.csv`. The scores have not been checked against a full human review.
- Code and an AI model find the actions, and both can make mistakes. "Not found" means the tool did not find it, not that it surely did not happen.

## Data and licence

AppTek Call-Center Dialogues by AppTek.ai: [dataset](https://huggingface.co/datasets/apptek-com/apptek_callcenter_dialogues), [paper](https://arxiv.org/abs/2604.27543), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

Changes made: the audio was transcribed again with Whisper, speaker turns were merged, agents were renumbered, and AI scores were added. The files in `data/` are shared under the same licence. No audio is stored here.
