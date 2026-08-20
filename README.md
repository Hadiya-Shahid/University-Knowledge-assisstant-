# Duke University RAG & Virtual Assistant API

A complete Retrieval-Augmented Generation (RAG) web application and embeddable chat widget for Duke University websites. Powered by **FastAPI**, **Google Gemini API** (`gemini-embedding-2` and `gemini-3.5-flash`), **ChromaDB**, and **BeautifulSoup4**.

---

## 🌟 Features

- **Automated Web Crawler**: Scrapes Duke University domain (`duke.edu`) and subdomains, filtering non-HTML assets, navigation menus, headers, and footers.
- **Semantic Vector Indexing**: Splits text into sliding window overlapping chunks and generates vector embeddings stored in a persistent ChromaDB database.
- **Grounded Q&A Engine**: Answers user queries strictly using retrieved context with inline hyperlinked citations (`[Page Title](URL)`).
- **FastAPI Web Interface & Dashboard**: Interactive control panel (`http://localhost:8000`) for querying the AI, triggering web crawls, monitoring status, and clearing vector data.
- **Embeddable Chat Widget**: Lightweight floating JavaScript widget (`/static/widget.js`) ready to embed on any external webpage.
- **Production-Ready Security**: IP-based rate limiting, Admin Token protection (`X-Admin-Token`), and exponential backoff retry mechanisms for Google Gemini API quota limits.

---

## 🏗️ Project Architecture

```
university-rag/
├── config.py             # Global paths, environment variables & model settings
├── crawler.py            # Recursive web crawler for duke.edu subdomains
├── indexer.py            # Sliding window text chunking & ChromaDB vector storage
├── rag_engine.py         # Context retrieval & Gemini LLM response generator
├── main.py               # FastAPI application, background workers & API routes
├── test_pipeline.py      # Automated unit tests for crawler, indexer & validator
├── requirements.txt      # Python dependencies
├── .env.example          # Template for environment variables
├── .gitignore            # Git exclusion rules
├── static/               # Static assets (embeddable widget JS & CSS)
└── templates/            # Web UI control panel HTML template
```

---

## ⚙️ Setup & Installation

### 1. Prerequisites
- Python **3.10+**
- A Google Gemini API Key (obtain from [Google AI Studio](https://aistudio.google.com/))

### 2. Clone Repository & Setup Virtual Environment

```bash
git clone <repository-url>
cd university-rag

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# macOS / Linux:
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Copy `.env.example` to `.env` and fill in your API key and admin credentials:

```bash
cp .env.example .env
```

Edit `.env`:

```env
# Required: Gemini API Key
GEMINI_API_KEY=your_actual_gemini_api_key_here

# Required for crawl and clear endpoints
ADMIN_TOKEN=replace_with_a_long_random_admin_token

# Allowed CORS origins
CORS_ORIGINS=http://127.0.0.1:8000,http://localhost:8000

HOST=127.0.0.1
PORT=8000
```

---

## 🚀 Running the Application

Start the FastAPI server:

```bash
python main.py
```

Or using `uvicorn` directly:

```bash
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Open your browser and navigate to:
- **Web Interface Dashboard**: `http://127.0.0.1:8000`
- **Interactive OpenAPI Docs**: `http://127.0.0.1:8000/docs`

---

## 🧪 Running Unit Tests

Run the automated test suite to verify crawler cleaning, text chunking, URL validation, and index clearing:

```bash
python -m unittest test_pipeline.py
```

---

## 📡 API Endpoints Summary

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Serves the interactive control panel UI | No |
| `GET` | `/api/status` | Returns system health, total chunks, & crawl progress | No |
| `POST` | `/api/query` | Submits a user question to RAG engine (rate-limited) | No |
| `POST` | `/api/crawl` | Triggers background crawling & indexing | Yes (`X-Admin-Token`) |
| `POST` | `/api/clear` | Clears vector index and scraped JSON cache | Yes (`X-Admin-Token`) |
| `GET` | `/static/widget.js` | Serves embeddable floating chat widget script | No |

---

## 💬 Embeddable Chat Widget Usage

To embed the virtual assistant widget on any HTML page, add the following script tag before the closing `</body>` tag:

```html
<script src="http://127.0.0.1:8000/static/widget.js" defer></script>
```

---

## 📄 License

MIT License.
