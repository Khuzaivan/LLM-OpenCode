import json
import numpy as np
from sentence_transformers import SentenceTransformer
import mysql.connector

# 1. Load Model Embedding
print("Loading model embedding...")
model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')

# 2. Konfigurasi MariaDB
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '',  # Sesuaikan password XAMPP/MariaDB Anda jika ada
    'database': 'mcp_demo_db',
    'port': 3306
}

def cosine_similarity(v1, v2):
    """Menghitung kemiripan antara dua vektor (0.0 s.d 1.0)."""
    return np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2))

def search_knowledge_base(query, top_k=3):
    print(f"\n==========================================")
    print(f"Pertanyaan User: '{query}'")
    print(f"==========================================")
    
    # Generate vector embedding dari pertanyaan user
    query_vector = model.encode(query).tolist()
    
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor(dictionary=True)
    
    # Ambil semua data teks dan vektor dari database
    cursor.execute("SELECT id, document_name, topic, chunk_content, embedding FROM documents")
    rows = cursor.fetchall()
    
    results = []
    for row in rows:
        db_vector = json.loads(row['embedding'])
        score = cosine_similarity(query_vector, db_vector)
        results.append({
            'document_name': row['document_name'],
            'topic': row['topic'],
            'chunk_content': row['chunk_content'],
            'score': score
        })
        
    # Urutkan berdasarkan score tertinggi
    results.sort(key=lambda x: x['score'], reverse=True)
    
    # Tampilkan top_k hasil paling relevan
    print(f"\nTop {top_k} Hasil RAG dari Database:\n")
    for idx, item in enumerate(results[:top_k]):
        print(f"[{idx + 1}] Score Kemiripan: {item['score']:.4f}")
        print(f"    Sumber: {item['document_name']} | Topik: {item['topic']}")
        print(f"    Isi Teks: {item['chunk_content']}\n")
        
    cursor.close()
    conn.close()

if __name__ == "__main__":
    # Test Pertanyaan 1: Tentang Kode Teh & Aroma Wheel
    search_knowledge_base("TEH-GBG-001 aroma dan sensor")
    
    # Test Pertanyaan 2: Tentang Sensor E-Nose dan Aroma Melati / Jasmine
    search_knowledge_base("Sensor apa yang sensitif terhadap aroma Jasmine atau Floral?")