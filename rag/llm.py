import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import LLM_PROVIDER, GROQ_API_KEY, OPENAI_API_KEY, GROQ_MODEL, OPENAI_MODEL

def get_llm_response(prompt: str, system: str = "You are a helpful AI assistant.", json_mode: bool = False) -> str:
    if LLM_PROVIDER == "groq":
        from groq import Groq
        client = Groq(api_key=GROQ_API_KEY)
        kwargs = {"response_format": {"type": "json_object"}} if json_mode else {}
        resp = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=4096,
            **kwargs
        )
        return resp.choices[0].message.content
    else:
        from openai import OpenAI
        client = OpenAI(api_key=OPENAI_API_KEY)
        kwargs = {"response_format": {"type": "json_object"}} if json_mode else {}
        resp = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=4096,
            **kwargs
        )
        return resp.choices[0].message.content
