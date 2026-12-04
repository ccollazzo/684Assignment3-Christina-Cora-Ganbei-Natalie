"""Thin wrappers around the three provider SDKs, with retries."""
import os
import time


def _retry(fn, tries=6):
    for i in range(tries):
        try:
            return fn()
        except Exception as e:  # rate limits, timeouts, 5xx
            if i == tries - 1:
                raise
            wait = 2 ** i
            print(f"  retry in {wait}s after: {type(e).__name__}: {e}")
            time.sleep(wait)


def complete(provider, model, system, user, max_tokens=1024, json_mode=False):
    """Return the model's text reply."""
    if provider == "anthropic":
        import anthropic
        client = anthropic.Anthropic()  # ANTHROPIC_API_KEY
        def call():
            r = client.messages.create(model=model, max_tokens=max_tokens, system=system,
                                       messages=[{"role": "user", "content": user}])
            return "".join(b.text for b in r.content if b.type == "text")
        return _retry(call)

    if provider == "google":
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                              http_options=types.HttpOptions(api_version="v1beta"))
        def call():
            r = client.models.generate_content(
                model=model, contents=user,
                config=types.GenerateContentConfig(system_instruction=system,
                                                   max_output_tokens=max_tokens))
            return r.text or ""
        return _retry(call)

    if provider == "openai":
        from openai import OpenAI
        client = OpenAI()  # OPENAI_API_KEY
        def call():
            kwargs = dict(model=model, messages=[{"role": "system", "content": system},
                                                 {"role": "user", "content": user}])
            if json_mode:
                kwargs["response_format"] = {"type": "json_object"}
            r = client.chat.completions.create(**kwargs)
            return r.choices[0].message.content
        return _retry(call)

    raise ValueError(provider)
