import time
import chromadb
from google import genai
from google.genai import types
from typing import List, Dict, Any, Tuple

import config


def is_retryable_api_error(error: Exception) -> bool:
    """Identifies temporary Gemini failures that are safe to retry."""
    error_text = str(error).lower()
    retryable_markers = (
        "429", "quota", "exhausted", "limit", "rate",
        "500", "502", "503", "504", "unavailable", "high demand",
        "temporarily", "deadline exceeded", "timeout",
    )
    return any(marker in error_text for marker in retryable_markers)


class DukeRAGEngine:
    def __init__(self):
        self.gemini_client = (
            genai.Client(api_key=config.GEMINI_API_KEY) if config.GEMINI_API_KEY else None
        )
            
        # Initialize persistent ChromaDB client
        self.chroma_client = chromadb.PersistentClient(path=str(config.CHROMA_DB_DIR))
        
        # Get collection
        self.collection = self.chroma_client.get_or_create_collection(
            name="duke_university_rag",
            metadata={"hnsw:space": "cosine"}
        )

    def search_context(self, query: str, top_k: int = 6) -> List[Dict[str, Any]]:
        """Finds the most relevant chunks in ChromaDB for a given query."""
        if self.collection.count() == 0:
            print("Warning: Database collection is empty. Search will return no results.")
            return []
            
        try:
            # Generate embedding for the user query with retry logic
            max_retries = 3
            base_delay = 2.0
            query_embedding = None
            
            for attempt in range(max_retries):
                try:
                    if not self.gemini_client:
                        raise ValueError("GEMINI_API_KEY is not set. Cannot search the knowledge base.")
                    response = self.gemini_client.models.embed_content(
                        model=config.EMBEDDING_MODEL,
                        contents=query,
                    )
                    query_embedding = response.embeddings[0].values if response.embeddings else None
                    if query_embedding:
                        break
                except Exception as e:
                    if attempt < max_retries - 1 and is_retryable_api_error(e):
                        delay = base_delay * (2 ** attempt)
                        print(f"Temporary Gemini error during search. Retrying in {delay:.1f}s... (Attempt {attempt+1}/{max_retries})")
                        time.sleep(delay)
                    else:
                        raise e
            
            if not query_embedding:
                raise ValueError("Could not generate embedding for query.")
                
            # Search ChromaDB
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k
            )
            
            formatted_results = []
            if not results or not results["documents"]:
                return []
                
            documents = results["documents"][0]
            metadatas = results["metadatas"][0]
            distances = results["distances"][0]
            
            for doc, meta, dist in zip(documents, metadatas, distances):
                # Calculate confidence / similarity score from cosine distance
                # Cosine distance ranges from 0 to 2, where 0 means identical
                similarity = 1.0 - (dist / 2.0)
                
                formatted_results.append({
                    "text": doc,
                    "url": meta.get("url"),
                    "title": meta.get("title", "Duke University Page"),
                    "similarity": similarity
                })
                
            return formatted_results
        except Exception as e:
            print(f"Error during semantic search: {e}")
            raise RuntimeError("The AI search service is temporarily unavailable.") from e

    def answer_query(self, query: str) -> Tuple[str, List[Dict[str, str]]]:
        """Runs the semantic search, formats prompt, queries LLM, and extracts sources."""
        if not config.validate_config():
            return (
                "System Error: GEMINI_API_KEY is missing. Please set it in your .env file to enable the chatbot.",
                []
            )
            
        # 1. Retrieve relevant contexts
        try:
            contexts = self.search_context(query)
        except Exception:
            return (
                "The AI service is temporarily busy. Please try your question again in a moment.",
                [],
            )
        
        if not contexts:
            return (
                "I apologize, but I don't have any information on that topic in my database. "
                "Could you please try asking something else, or specify a different topic?",
                []
            )
            
        # 2. Format context block and unique sources
        context_str_list = []
        unique_sources = {}
        
        for idx, ctx in enumerate(contexts):
            context_str_list.append(
                f"[Document {idx+1}]\n"
                f"Source: {ctx['title']}\n"
                f"URL: {ctx['url']}\n"
                f"Content: {ctx['text']}\n"
            )
            # Collect unique sources
            url = ctx['url']
            if url not in unique_sources:
                unique_sources[url] = ctx['title']
                
        context_block = "\n---\n".join(context_str_list)
        
        # List of source objects for front-end rendering
        sources_list = [{"title": title, "url": url} for url, title in unique_sources.items()]
        
        # 3. Construct System Prompt
        system_prompt = (
            "You are the official Duke University Virtual Assistant, representing Duke University. "
            "Your job is to provide professional, accurate, and helpful answers to queries using ONLY the context provided below.\n\n"
            "CRITICAL INSTRUCTIONS:\n"
            "1. Rely strictly on the information in the provided context. If the context does not contain the answer, "
            "state: \"I apologize, but I couldn't find information about that on the Duke website. You can try searching "
            "directly on Duke's main search page or contact university admissions/support.\"\n"
            "2. Never make up or assume facts, URLs, or contact numbers that are not in the context.\n"
            "3. Format your response clearly. Use paragraphs, bullet points, or bold text where appropriate to make it professional.\n"
            "4. Provide inline citations. When you state a fact or answer a question from a specific page, cite it inline "
            "using the format: `[Page Title](URL)`. Do not use generic link text like '[Source]' or '[Link]', always use the actual "
            "page title or a specific relevant phrase as the link text.\n\n"
            f"Here is the context:\n{context_block}\n\n"
            f"User Question: {query}\n\n"
            "Answer:"
        )
        
        # 4. Generate Answer using Gemini LLM
        try:
            max_retries = 3
            base_delay = 2.0
            response = None
            
            for attempt in range(max_retries):
                try:
                    if not self.gemini_client:
                        raise ValueError("GEMINI_API_KEY is not set. Cannot generate an answer.")
                    response = self.gemini_client.models.generate_content(
                        model=config.GENERATION_MODEL,
                        contents=system_prompt,
                        config=types.GenerateContentConfig(temperature=0.2),
                    )
                    break
                except Exception as e:
                    if attempt < max_retries - 1 and is_retryable_api_error(e):
                        delay = base_delay * (2 ** attempt)
                        print(f"Temporary Gemini error during generation. Retrying in {delay:.1f}s... (Attempt {attempt+1}/{max_retries})")
                        time.sleep(delay)
                    else:
                        raise e
            
            answer = response.text if response else ""
            
            # Post-processing: make sure the model output isn't completely empty
            if not answer or not answer.strip():
                answer = "I apologize, but I was unable to generate a response. Please try rephrasing your question."
                
            return answer, sources_list
            
        except Exception as e:
            print(f"Error calling Gemini Generation API: {e}")
            if is_retryable_api_error(e):
                return "The AI service is temporarily busy. Please try your question again in a moment.", []
            return "I wasn't able to generate an answer right now. Please try again shortly.", []

if __name__ == "__main__":
    # Quick debug run
    config.validate_config()
    try:
        engine = DukeRAGEngine()
        ans, src = engine.answer_query("What is Duke University?")
        print("Answer:\n", ans)
        print("Sources:\n", src)
    except Exception as e:
        print("Engine check skipped/failed:", e)
