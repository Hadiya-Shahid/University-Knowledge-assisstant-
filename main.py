import hmac
import time
import threading
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import shutil

import config
from crawler import DukeCrawler
from indexer import DukeIndexer
from rag_engine import DukeRAGEngine

# Initialize FastAPI
app = FastAPI(title="Duke University RAG API", version="1.0.0")

# Enable CORS for external website widget integrations
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for widget embedding and local testing
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount the static directory to serve the embeddable chat widget script
app.mount("/static", StaticFiles(directory="static"), name="static")

# Global crawler status
crawl_lock = threading.Lock()
crawl_progress = {
    "status": "idle",
    "scraped_count": 0,
    "max_pages": 0,
    "current_url": "",
    "error": None
}

class QueryRequest(BaseModel):
    query: str

class CrawlRequest(BaseModel):
    url: str = "https://duke.edu"
    max_pages: int = Field(default=20, ge=1, le=config.MAX_CRAWL_PAGES)


def require_admin_token(x_admin_token: str | None = Header(default=None)) -> None:
    """Protect state-changing endpoints from unauthorised browser requests."""
    if not config.ADMIN_TOKEN or config.ADMIN_TOKEN == "replace_with_a_long_random_admin_token":
        raise HTTPException(
            status_code=503,
            detail="ADMIN_TOKEN must be configured before crawl or clear operations are enabled.",
        )
    if not x_admin_token or not hmac.compare_digest(x_admin_token, config.ADMIN_TOKEN):
        raise HTTPException(status_code=401, detail="A valid X-Admin-Token header is required.")

# Simple IP-based rate limiter to protect Gemini API quota in production
rate_limit_records = {}  # ip -> list of timestamps

def rate_limiter(request: Request) -> None:
    """Limits queries per IP address to prevent Gemini API quota abuse."""
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    
    # Prune records older than 60 seconds
    if client_ip in rate_limit_records:
        rate_limit_records[client_ip] = [t for t in rate_limit_records[client_ip] if now - t < 60]
    else:
        rate_limit_records[client_ip] = []
        
    # Max 20 queries per minute per IP
    if len(rate_limit_records[client_ip]) >= 20:
        raise HTTPException(
            status_code=429,
            detail="Too many queries from this IP. Please wait a minute before asking again.",
        )
        
    rate_limit_records[client_ip].append(now)

# ----------------- Crawl Worker Thread -----------------
def run_crawling_and_indexing(url: str, max_pages: int):
    global crawl_progress
    try:
        # 1. Start Crawling
        with crawl_lock:
            crawl_progress.update({
                "status": "crawling",
                "scraped_count": 0,
                "max_pages": max_pages,
                "current_url": url,
                "error": None
            })
            
        crawler = DukeCrawler(start_url=url, max_pages=max_pages)
        
        def progress_callback(status_dict):
            with crawl_lock:
                crawl_progress.update(status_dict)
                
        crawler.start_crawling(progress_callback=progress_callback)
        
        # Check if crawling was successful or stopped
        if crawler.status == "completed" or crawler.scraped_count > 0:
            # 2. Start Indexing
            with crawl_lock:
                crawl_progress["status"] = "indexing"
                
            print("Crawl completed. Beginning indexing into ChromaDB...")
            indexer = DukeIndexer()
            indexer.index_all_new_files()
            
            with crawl_lock:
                crawl_progress["status"] = "idle"
                crawl_progress["current_url"] = "Success! Crawled and indexed successfully."
        else:
            with crawl_lock:
                crawl_progress["status"] = "failed"
                crawl_progress["error"] = "No pages were scraped. Check link validity."
                
    except Exception as e:
        print(f"Error in background crawl task: {e}")
        with crawl_lock:
            crawl_progress["status"] = "failed"
            crawl_progress["error"] = str(e)

# ----------------- Endpoints -----------------

@app.get("/api/status")
def get_status():
    """Returns database size, scraped count, and current crawling progress."""
    raw_files_count = len(list(config.RAW_DATA_DIR.glob("*.json")))
    
    try:
        indexer = DukeIndexer()
        db_stats = indexer.get_stats()
        db_chunks = db_stats.get("total_chunks", 0)
    except Exception:
        db_chunks = 0
        
    return {
        "crawled_pages": raw_files_count,
        "database_chunks": db_chunks,
        "crawler": crawl_progress,
        "api_key_configured": bool(config.GEMINI_API_KEY and config.GEMINI_API_KEY != "your_gemini_api_key_here")
    }

@app.post("/api/crawl")
def trigger_crawl(
    request: CrawlRequest,
    background_tasks: BackgroundTasks,
    _: None = Depends(require_admin_token),
):
    """Triggers background scraping and indexing of Duke subdomains."""
    crawler = DukeCrawler(start_url=request.url, max_pages=request.max_pages)
    if not crawler.is_valid_url(request.url):
        raise HTTPException(
            status_code=400,
            detail="The crawl URL must use HTTP(S) and be duke.edu or a duke.edu subdomain.",
        )

    # Check if a crawl is already active
    with crawl_lock:
        if crawl_progress["status"] in ["queued", "crawling", "indexing"]:
            raise HTTPException(status_code=400, detail="A crawl or index process is already running.")
        crawl_progress.update({
            "status": "queued",
            "scraped_count": 0,
            "max_pages": request.max_pages,
            "current_url": request.url,
            "error": None,
        })

    # Trigger background task
    background_tasks.add_task(run_crawling_and_indexing, request.url, request.max_pages)
    return {"message": "Crawl job triggered in background.", "target": request.url}

@app.post("/api/query")
def query_rag(
    request: QueryRequest,
    _: None = Depends(rate_limiter),
):
    """Retrieves relevant contexts and answers the user's question using RAG."""
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")
        
    try:
        engine = DukeRAGEngine()
        answer, sources = engine.answer_query(request.query)
        return {"answer": answer, "sources": sources}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/clear")
def clear_database(_: None = Depends(require_admin_token)):
    """Wipes ChromaDB collection and raw files so users can start fresh."""
    global crawl_progress
    with crawl_lock:
        if crawl_progress["status"] in ["crawling", "indexing"]:
            raise HTTPException(status_code=400, detail="Cannot clear database while crawler is running.")
            
    try:
        # Delete all scraped JSON files in RAW_DATA_DIR
        if config.RAW_DATA_DIR.exists():
            for item in config.RAW_DATA_DIR.glob("*.json"):
                try:
                    item.unlink()
                except Exception as e:
                    print(f"Error removing raw JSON file {item}: {e}")
        config.RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
        
        # Clear ChromaDB collections cleanly via Chroma DB client API
        indexer = DukeIndexer()
        indexer.clear_index()
        
        return {"message": "All database indexes and raw page files have been successfully cleared."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to clear database: {str(e)}")

# Serve the HTML frontend
@app.get("/", response_class=HTMLResponse)
def get_dashboard():
    """Loads the main control panel and preview interface."""
    templates_path = config.BASE_DIR / "templates" / "index.html"
    if not templates_path.exists():
        return "<h3>System Error: templates/index.html not found.</h3>"
    
    with open(templates_path, "r", encoding="utf-8") as f:
        return f.read()

if __name__ == "__main__":
    import uvicorn
    # Keep reload disabled because the project-local .python runtime lives
    # inside this folder; watching it causes repeated reloads while packages
    # are imported or updated.
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=False)
