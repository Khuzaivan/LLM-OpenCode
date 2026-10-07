from fastapi import FastAPI
from pydantic import BaseModel
import json
import numpy as np
from sentence_transformers import SentenceTransformer
import mysql.connector

app = FastAPI()

# 1. PERBAIKAN UTAMA: Load model SEKALI SAJA di luar endpoint (Global Variable)
print("Loading model embedding ke RAM...")
model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')

db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '', # Sesuaikan password MariaDB
    'database': 'mcp_demo_db',
    'port': 3306
}

class QueryRequest(BaseModel):
    prompt: str

def cosine_similarity(v1, v2):
    return np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2))

@app.post("/api/rag-search")
def rag_search(request: QueryRequest):
    # Encoding query cepat karena model sudah standby di RAM
    query_vector = model.encode(request.prompt).tolist()
    
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT document_name, topic, chunk_content, embedding FROM documents")
    rows = cursor.fetchall()
    
    results = []
    for row in rows:
        db_vector = json.loads(row['embedding'])
        score = cosine_similarity(query_vector, db_vector)
        results.append({
            'document_name': row['document_name'],
            'topic': row['topic'],
            'chunk_content': row['chunk_content'],
            'score': float(score)
        })
        
    results.sort(key=lambda x: x['score'], reverse=True)
    top_context = results[:3]
    
    cursor.close()
    conn.close()
    
    return {"status": "success", "context": top_context}