import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from rag.vectorstore import query
from rag.llm import get_llm_response

def ask(question: str, history: list = [], collection_name: str = "neuranote") -> dict:
    """RAG-based Q&A with citations."""
    chunks = query(question, n_results=5, collection_name=collection_name)
    if not chunks:
        return {"answer": "No sources added yet. Please add a YouTube video, website, or document first!", "sources": []}
    
    context = "\n\n---\n\n".join(f"[Source: {c['title']}]\n{c['text']}" for c in chunks)
    
    history_text = ""
    for h in history[-4:]:
        history_text += f"User: {h['user']}\nAssistant: {h['assistant']}\n\n"
    
    prompt = f"""Use the following sources to answer the question. 
Always cite which source you used (e.g., [Source: title]).
If you don't know, say so — don't make up facts.

SOURCES:
{context}

CONVERSATION HISTORY:
{history_text}

QUESTION: {question}

ANSWER:"""
    
    answer = get_llm_response(prompt)
    sources = list({c["title"]: c for c in chunks}.values())
    return {"answer": answer, "sources": sources}
