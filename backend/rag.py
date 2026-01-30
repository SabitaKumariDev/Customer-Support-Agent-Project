"""
RAG (Retrieval Augmented Generation) module for AcmeCloud Support Agent
Uses FAISS for vector storage and similarity search
"""
import os
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
import numpy as np
import logging
import hashlib

logger = logging.getLogger(__name__)

KB_DOCS_PATH = Path(__file__).parent / "kb_docs"

class SimpleEmbeddings:
    """Simple TF-IDF based embeddings for demo purposes"""
    
    def __init__(self):
        self.vocabulary = {}
        self.idf = {}
        self.doc_count = 0
    
    def _tokenize(self, text: str) -> List[str]:
        """Simple tokenization"""
        import re
        text = text.lower()
        tokens = re.findall(r'\b\w+\b', text)
        return tokens
    
    def fit(self, texts: List[str]):
        """Build vocabulary and IDF"""
        self.doc_count = len(texts)
        doc_freq = {}
        
        for text in texts:
            tokens = set(self._tokenize(text))
            for token in tokens:
                doc_freq[token] = doc_freq.get(token, 0) + 1
        
        # Build vocabulary
        self.vocabulary = {word: idx for idx, word in enumerate(doc_freq.keys())}
        
        # Calculate IDF
        for word, freq in doc_freq.items():
            self.idf[word] = np.log(self.doc_count / (1 + freq))
    
    def embed(self, text: str) -> np.ndarray:
        """Convert text to embedding vector"""
        tokens = self._tokenize(text)
        tf = {}
        for token in tokens:
            tf[token] = tf.get(token, 0) + 1
        
        # Normalize TF
        max_tf = max(tf.values()) if tf else 1
        
        # Create vector
        vector = np.zeros(len(self.vocabulary))
        for token, freq in tf.items():
            if token in self.vocabulary:
                idx = self.vocabulary[token]
                vector[idx] = (freq / max_tf) * self.idf.get(token, 0)
        
        # Normalize
        norm = np.linalg.norm(vector)
        if norm > 0:
            vector = vector / norm
        
        return vector
    
    def embed_documents(self, texts: List[str]) -> List[np.ndarray]:
        """Embed multiple documents"""
        return [self.embed(text) for text in texts]

class KnowledgeBase:
    _instance = None
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        self.documents = []
        self.embeddings = []
        self.metadatas = []
        self.embedder = SimpleEmbeddings()
    
    async def initialize(self, api_key: str = None):
        """Initialize the knowledge base with simple embeddings"""
        if self._initialized:
            return
        
        # Load documents from kb_docs
        texts = []
        metadatas = []
        
        for md_file in KB_DOCS_PATH.glob("*.md"):
            with open(md_file, "r") as f:
                content = f.read()
            
            # Split into chunks
            chunks = self._split_text(content, chunk_size=500, overlap=50)
            
            for chunk in chunks:
                texts.append(chunk)
                metadatas.append({
                    "source": md_file.name,
                    "title": md_file.stem.replace("_", " ").title()
                })
        
        # Fit embedder and create embeddings
        self.embedder.fit(texts)
        self.documents = texts
        self.embeddings = self.embedder.embed_documents(texts)
        self.metadatas = metadatas
        
        self._initialized = True
        logger.info(f"Knowledge base initialized with {len(texts)} chunks from {len(list(KB_DOCS_PATH.glob('*.md')))} documents")
    
    def _split_text(self, text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
        """Split text into overlapping chunks"""
        chunks = []
        paragraphs = text.split('\n\n')
        
        current_chunk = ""
        for para in paragraphs:
            if len(current_chunk) + len(para) < chunk_size:
                current_chunk += para + "\n\n"
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = para + "\n\n"
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return chunks if chunks else [text]
    
    async def search(self, query: str, k: int = 3) -> List[Dict[str, Any]]:
        """Search the knowledge base for relevant documents"""
        if not self._initialized:
            raise RuntimeError("Knowledge base not initialized")
        
        # Embed query
        query_embedding = self.embedder.embed(query)
        
        # Calculate similarities
        similarities = []
        for idx, doc_embedding in enumerate(self.embeddings):
            similarity = np.dot(query_embedding, doc_embedding)
            similarities.append((idx, similarity))
        
        # Sort by similarity
        similarities.sort(key=lambda x: x[1], reverse=True)
        
        # Get top k results
        results = []
        for idx, score in similarities[:k]:
            results.append({
                "content": self.documents[idx],
                "source": self.metadatas[idx]["source"],
                "title": self.metadatas[idx]["title"],
                "relevance_score": float(score)
            })
        
        return results
    
    def get_document_titles(self) -> List[str]:
        """Get list of all document titles in the knowledge base"""
        titles = []
        for md_file in KB_DOCS_PATH.glob("*.md"):
            titles.append(md_file.stem.replace("_", " ").title())
        return titles
    
    def get_document_content(self, title: str) -> Optional[str]:
        """Get full content of a document by title"""
        # Convert title back to filename
        filename = title.lower().replace(" ", "_") + ".md"
        filepath = KB_DOCS_PATH / filename
        
        if filepath.exists():
            with open(filepath, "r") as f:
                return f.read()
        
        # Try finding by partial match
        for md_file in KB_DOCS_PATH.glob("*.md"):
            file_title = md_file.stem.replace("_", " ").title()
            if file_title.lower() == title.lower():
                with open(md_file, "r") as f:
                    return f.read()
        
        return None

# Singleton instance
knowledge_base = KnowledgeBase()
