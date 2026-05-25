import chromadb
from chromadb.utils import embedding_functions
from langchain_text_splitters import RecursiveCharacterTextSplitter
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import CHROMA_PATH, EMBED_MODEL, CHUNK_SIZE, CHUNK_OVERLAP
import hashlib

# Embedding function (local, free)
ef = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=EMBED_MODEL)
client = chromadb.PersistentClient(path=CHROMA_PATH)

def get_collection(name: str = "neuranote"):
    return client.get_or_create_collection(name=name, embedding_function=ef)

def add_source(doc: dict, collection_name: str = "neuranote"):
    """Chunk and add a source document to vector DB."""
    if not doc.get("content"):
        return 0
    
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
    )
    chunks = splitter.split_text(doc["content"])
    collection = get_collection(collection_name)
    
    ids, docs, metas = [], [], []
    for i, chunk in enumerate(chunks):
        uid = hashlib.md5(f"{doc['source']}_{i}_{chunk[:50]}".encode()).hexdigest()
        ids.append(uid)
        docs.append(chunk)
        metas.append({
            "source": doc["source"],
            "source_type": doc.get("source_type", "unknown"),
            "title": doc.get("title", ""),
        })
    
    # Upsert in batches of 100
    batch = 100
    for i in range(0, len(ids), batch):
        collection.upsert(ids=ids[i:i+batch], documents=docs[i:i+batch], metadatas=metas[i:i+batch])
    
    return len(chunks)

def query(question: str, n_results: int = 5, collection_name: str = "neuranote"):
    """Retrieve relevant chunks for a question."""
    collection = get_collection(collection_name)
    results = collection.query(query_texts=[question], n_results=n_results)
    chunks = results["documents"][0]
    metas = results["metadatas"][0]
    return [{"text": c, "source": m["source"], "title": m["title"]} for c, m in zip(chunks, metas)]

def get_all_sources(collection_name: str = "neuranote") -> list:
    """Get list of unique sources added."""
    collection = get_collection(collection_name)
    result = collection.get(include=["metadatas"])
    seen = set()
    sources = []
    for m in result["metadatas"]:
        key = m["source"]
        if key not in seen:
            seen.add(key)
            sources.append(m)
    return sources

def delete_source(source_url: str, collection_name: str = "neuranote"):
    collection = get_collection(collection_name)
    result = collection.get(include=["metadatas"])
    ids_to_delete = [
        result["ids"][i]
        for i, m in enumerate(result["metadatas"])
        if m["source"] == source_url
    ]
    if ids_to_delete:
        collection.delete(ids=ids_to_delete)
    return len(ids_to_delete)
