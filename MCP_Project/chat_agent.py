import requests, json
from typing import Optional

# Use Ollama's HTTP endpoint directly (no 'openai' package required)
BASE_OLLAMA = "http://localhost:11434/v1"

API = "http://127.0.0.1:8000"

def get_kpis(supplier: str, period: Optional[str] = None):
    payload = {"supplier": supplier}
    if period: payload["period"] = period
    r = requests.post(f"{API}/get_kpis", json=payload, timeout=10)
    r.raise_for_status()
    return r.json()

def get_actions(supplier: str):
    r = requests.post(f"{API}/get_actions", json={"supplier": supplier}, timeout=10)
    r.raise_for_status()
    return r.json()
# Use Ollama’s HTTP chat/completions endpoint directly (no 'openai' package required)
MODEL = "llama3.2:3b"  # or "llama3.1:8b"

SYSTEM = (
  "You are a procurement assistant. "
  "User will ask questions like 'how is ZENCO performing?' or 'actions for ACME'. "
  "First, decide an intent: {kpis|actions|both|clarify}. "
  "If kpis or both, you MUST call the provided get_kpis() function with supplier (and optional period). "
  "If actions or both, you MUST call get_actions(). "
  "Then answer concisely with numeric KPIs and 2 bullet recommendations if available. "
  "If supplier is missing, ask for it."
)
def llm(text: str):
    url = f"{BASE_OLLAMA}/chat/completions"
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": text}
        ],
        "temperature": 0.2
    }
    r = requests.post(url, json=payload, timeout=30)
    r.raise_for_status()
    data = r.json()
    return data["choices"][0]["message"]["content"]

def chat():
    print("Ask things like:\n"
          "- How is ACME performing for 2024-11?\n"
          "- What actions for ZENCO?\n"
          "- Give me a summary for ACME.\n"
          "Type 'exit' to quit.\n")
    while True:
        q = input("You: ").strip()
        if q.lower() in {"exit","quit"}:
            break

    
        supplier = None
        period = None
     
        toks = [t.strip(",.?") for t in q.split()]
        for t in toks:
            if t.isupper() and len(t) >= 3:
                supplier = t

        for t in toks:
            if len(t) == 7 and t[4] == "-" and t[:4].isdigit() and t[5:].isdigit():
                period = t
        if not supplier:
            print("Assistant:\n Please specify a supplier name (e.g., ACME or ZENCO).\n")
            continue


        lower = q.lower()
        need_kpis = any(s in lower for s in ["how is", "kpi", "performance", "summary", "report", "metrics"])
        need_actions = any(s in lower for s in ["action", "recommend", "what should", "next steps"])
        if not (need_kpis or need_actions):
            need_kpis = True  # default

        try:
            kpis_json = get_kpis(supplier, period) if need_kpis else None
            actions_json = get_actions(supplier) if need_actions else None

            context = f"Supplier: {supplier}\n"
            if period:
                context += f"Period: {period}\n"
            if kpis_json:
                context += "KPIs JSON:\n" + json.dumps(kpis_json, indent=2) + "\n"
            if actions_json:
                context += "Actions JSON:\n" + json.dumps(actions_json, indent=2) + "\n"

            prompt = (
              "Using the context, produce a concise business answer. "
              "Include numeric KPI values if provided and 2 short bullet recommendations. "
              "Be direct and avoid fluff.\n\n" + context
            )
            answer = llm(prompt)
            print("\nAssistant:\n", answer, "\n")
        except Exception as e:
            print("Assistant:\n Error calling API:", e, "\n")

if __name__ == "__main__":
    chat()
