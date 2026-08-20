import json
import hashlib
import chromadb
from google import genai
from google.genai import types
from pathlib import Path
from typing import List, Dict, Any

import config

class DukeIndexer:
    def __init__(self):
        self.gemini_client = (
            genai.Client(api_key=config.GEMINI_API_KEY) if config.GEMINI_API_KEY else None
        )
        self.chroma_client = chromadb.PersistentClient(path=str(config.CHROMA_DB_DIR))
        self.collection = self.chroma_client.get_or_create_collection(
            name="duke_university_rag",
            metadata={"hnsw:space": "cosine"}  # Using cosine similarity for embeddings
        )

    def clear_index(self):
        """Wipes the ChromaDB collection completely."""
        try:
            collections = self.chroma_client.list_collections()
            for col in collections:
                col_name = col.name if hasattr(col, "name") else str(col)
                self.chroma_client.delete_collection(name=col_name)
        except Exception as e:
            print(f"Collection deletion notice: {e}")
            
        self.collection = self.chroma_client.get_or_create_collection(
            name="duke_university_rag",
            metadata={"hnsw:space": "cosine"}
        )

    def split_text(self, text: str, chunk_size: int = None, overlap: int = None) -> List[str]:
        """Splits text into overlapping chunks, attempting to break on word/paragraph boundaries."""
        chunk_size = chunk_size or config.CHUNK_SIZE
        overlap = overlap or config.CHUNK_OVERLAP
        
        chunks = []
        if not text:
            return chunks
            
        start = 0
        text_len = len(text)
        
        while start < text_len:
            end = min(start + chunk_size, text_len)
            
            # If we aren't at the end of the text, try to find a natural boundary to split on
            if end < text_len:
                # Look back up to 120 characters for a newline or space
                boundary = text.rfind('\n', end - 120, end)
                if boundary == -1:
                    boundary = text.rfind(' ', end - 120, end)
                if boundary != -1:
                    end = boundary + 1  # Include the separator
            
            chunk = text[start:end].strip()
            if len(chunk) > 20: 
                chunks.append(chunk)
                
            start = end - overlap
            if start >= text_len or end == text_len:
                break
                
        return chunks

    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generates embedding vectors for a batch of text chunks using Gemini API."""
        import time
        if not config.validate_config():
            raise ValueError("GEMINI_API_KEY is not set or invalid. Cannot generate embeddings.")
            
        max_retries = 5
        base_delay = 5.0
        
        for attempt in range(max_retries):
            try:
                if not self.gemini_client:
                    raise ValueError("GEMINI_API_KEY is not set. Cannot generate embeddings.")
                contents = [
                    types.Content(parts=[types.Part.from_text(text=text)])
                    for text in texts
                ]
                response = self.gemini_client.models.embed_content(
                    model=config.EMBEDDING_MODEL,
                    contents=contents,
                )
                return [embedding.values for embedding in response.embeddings]
            except Exception as e:
                err_str = str(e).lower()
                is_rate_limit = any(term in err_str for term in ["429", "quota", "exhausted", "limit", "rate"])
                if attempt < max_retries - 1 and is_rate_limit:
                    delay = base_delay * (2 ** attempt)
                    print(f"Rate limit / quota hit (429). Retrying in {delay:.1f} seconds... (Attempt {attempt + 1}/{max_retries})")
                    time.sleep(delay)
                else:
                    print(f"Error calling Gemini Embedding API: {e}")
                    raise e

    def _is_source_indexed(self, url: str, source_hash: str) -> bool:
        """Returns whether a raw page is already represented by the current index."""
        existing = self.collection.get(where={"url": url}, include=["metadatas"])
        metadatas = existing.get("metadatas") or []
        if not metadatas:
            return False

        stored_hashes = {metadata.get("source_hash") for metadata in metadatas}
        if stored_hashes == {source_hash}:
            return True

        # Preserve the pre-migration collection without spending quota to
        # recreate pages that have already been indexed. Newly indexed pages
        # carry source_hash and are updated whenever their content changes.
        if stored_hashes == {None}:
            print(f"Skipping existing legacy index for: {url}")
            return True

        return False

    def index_file(self, file_path: Path) -> int:
        """Reads a scraped JSON file, chunks it, embeds chunks, and indexes them in ChromaDB."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                
            url = data.get("url")
            title = data.get("title")
            text = data.get("text")
            
            if not url or not text:
                print(f"Skipping indexing for {file_path.name}: missing url or text.")
                return 0
                
            source_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
            if self._is_source_indexed(url, source_hash):
                return 0

            chunks = self.split_text(text)
            if not chunks:
                return 0
            
            url_hash = hashlib.sha256(url.encode()).hexdigest()
            
            # Generate embeddings for all chunks of this file
            print(f"Generating embeddings for {len(chunks)} chunks of: {title}")
            embeddings = self.generate_embeddings(chunks)
            if len(embeddings) != len(chunks):
                raise ValueError("Gemini returned an unexpected number of embeddings.")
            
            # Prepare data for ChromaDB
            ids = [f"{url_hash}_chunk_{i}" for i in range(len(chunks))]
            metadatas = [
                {
                    "url": url,
                    "title": title or "Duke University Page",
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "source_hash": source_hash,
                } for i in range(len(chunks))
            ]
            
            # Remove stale chunks when a previously indexed page changed.
            self.collection.delete(where={"url": url})

            # Upsert into ChromaDB.
            self.collection.upsert(
                ids=ids,
                embeddings=embeddings,
                metadatas=metadatas,
                documents=chunks
            )
            
            return len(chunks)
        except Exception as e:
            print(f"Failed to index file {file_path}: {e}")
            return 0

    def index_all_new_files(self) -> int:
        """Finds all raw JSON scraper files and indexes them in ChromaDB."""
        all_files = list(config.RAW_DATA_DIR.glob("*.json"))
        if not all_files:
            print("No scraped page files found to index. Run the crawler first!")
            return 0
            
        print(f"Found {len(all_files)} scraped page files. Indexing to ChromaDB...")
        total_chunks = 0
        
        for file_path in all_files:
            chunks_added = self.index_file(file_path)
            total_chunks += chunks_added
            
        print(f"Indexing complete. Successfully indexed {total_chunks} chunks.")
        return total_chunks

    def get_stats(self) -> Dict[str, Any]:
        """Returns stats about the index."""
        try:
            count = self.collection.count()
            return {
                "collection_name": self.collection.name,
                "total_chunks": count,
            }
        except Exception as e:
            return {"error": str(e)}

if __name__ == "__main__":
    # Test indexer (will fail if .env is not setup, which is expected before user inputs it)
    config.validate_config()
    try:
        indexer = DukeIndexer()
        print("Indexer initialized. Current stats:", indexer.get_stats())
    except Exception as e:
        print("Could not initialize indexer:", e)
