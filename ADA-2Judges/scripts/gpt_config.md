# GPT judge settings

Used by `python scripts/ada_attribution.py judge`. Keep this file in the ADA/ folder (next to ADA_Rubric.md).
This file is safe to share and commit: it holds no secrets. The API key goes in `ADA/.env` (see `.env.example`).

- model: gpt-4.1-mini
- temperature: 0
- chunk_chars: 12000
- batch_size: 20
- base_url: https://api.openai.com/v1

Notes
- model is the OpenAI model name. Replace it with the one your course or team specifies, and report it.
  Some reasoning models reject a temperature setting: if the API says so, delete the temperature line.
- chunk_chars is how much document text goes to GPT per request. batch_size is how many keyword passages GPT
  labels per request.
- Changing the model or any setting makes fresh API calls. The old responses stay in output/gpt_cache/.
