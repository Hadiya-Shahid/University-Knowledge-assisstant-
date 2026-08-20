import re
import time
import json
import urllib.parse
from bs4 import BeautifulSoup
import requests
from pathlib import Path
from config import RAW_DATA_DIR

class DukeCrawler:
    def __init__(self, start_url="https://duke.edu", max_pages=100, delay=1.0):
        self.start_url = start_url
        self.max_pages = max_pages
        self.delay = delay  
        self.visited = set()
        self.to_visit = [start_url]
        self.domain_limit = "duke.edu"
        self.scraped_count = 0
        self.failed_count = 0
        self.status = "idle"  
        self.current_url = ""

    def is_valid_url(self, url):
        """Filters out non-HTML files, social media links, and external domains."""
        try:
            parsed = urllib.parse.urlparse(url)
            hostname = (parsed.hostname or "").lower().rstrip(".")

            if parsed.scheme not in {"http", "https"}:
                return False
            if hostname != self.domain_limit and not hostname.endswith(f".{self.domain_limit}"):
                return False
            
            path = parsed.path.lower()
            excluded_extensions = [
                '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx',
                '.zip', '.tar', '.gz', '.png', '.jpg', '.jpeg', '.gif', '.svg',
                '.mp4', '.mp3', '.wav', '.avi', '.mov', '.css', '.js', '.xml', '.json'
            ]
            if any(path.endswith(ext) for ext in excluded_extensions):
                return False
            
            # Skip common non informational page fragments or actions
            if any(term in path for term in ['/login', '/logout', '/search', '/wp-admin']):
                return False
            
            # Skip query params that look like actions or search result pages
            if parsed.query:
                query_lower = parsed.query.lower()
                if any(q in query_lower for q in ['search', 'action', 'page_id', 'share']):
                    return False
                
            return True
        except Exception:
            return False

    def clean_text(self, html_content):
        """Extracts and cleans text from HTML, removing headers, footers, scripts, and navigation."""
        soup = BeautifulSoup(html_content, "html.parser")
        

        for element in soup(["script", "style", "nav", "footer", "header", "noscript", "iframe"]):
            element.decompose()
        
        main_content = None
        for selector in ["main", "article", "#content", ".content", "#main", ".main"]:
            main_content = soup.select_one(selector)
            if main_content:
                break
                
        # Fallback to body if no main selector matches
        content_source = main_content if main_content else soup.body
        if not content_source:
            content_source = soup
            
        # Get raw text
        text = content_source.get_text(separator="\n")
        
        # Clean up whitespace
        lines = [line.strip() for line in text.splitlines()]
        # Removing empty lines and other things 
        chunks = [line for line in lines if len(line) > 20]
        cleaned_text = "\n".join(chunks)
        
        # Cleaning extra white spaces 
        cleaned_text = re.sub(r'\n+', '\n', cleaned_text)
        cleaned_text = re.sub(r' {2,}', ' ', cleaned_text)
        
        return cleaned_text.strip()

    def get_links(self, html_content, current_url):
        """Extracts and resolves links from a page."""
        soup = BeautifulSoup(html_content, "html.parser")
        links = []
        for anchor in soup.find_all("a", href=True):
            href = anchor["href"]
            full_url = urllib.parse.urljoin(current_url, href)
            full_url = urllib.parse.urlsplit(full_url)._replace(fragment="").geturl()
            if self.is_valid_url(full_url):
                links.append(full_url)
        return links

    def save_page(self, url, title, text):
        """Saves scraped page content to a JSON file."""
        safe_name = re.sub(r'[^a-zA-Z0-9]', '_', url)
        if len(safe_name) > 150:
            safe_name = safe_name[:150]
        file_path = RAW_DATA_DIR / f"{safe_name}.json"
        
        data = {
            "url": url,
            "title": title,
            "text": text,
            "timestamp": time.time()
        }
        
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def start_crawling(self, progress_callback=None):
        """Starts recursive crawling of the Duke University site."""
        if not self.is_valid_url(self.start_url):
            self.status = "failed"
            raise ValueError("The crawl starting URL must be duke.edu or a duke.edu subdomain.")

        self.status = "crawling"
        print(f"Starting crawl from: {self.start_url} (Max pages: {self.max_pages})")
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) DukeRAG-Crawler/1.0"
        }
        
        while self.to_visit and self.scraped_count < self.max_pages:
            if self.status != "crawling":
                break
                
            self.current_url = self.to_visit.pop(0)
            
            if self.current_url in self.visited:
                continue
                
            self.visited.add(self.current_url)
            print(f"[{self.scraped_count + 1}/{self.max_pages}] Crawling: {self.current_url}")
            if progress_callback:
                progress_callback({
                    "scraped_count": self.scraped_count,
                    "max_pages": self.max_pages,
                    "current_url": self.current_url,
                    "status": self.status
                })
                
            try:
                response = requests.get(self.current_url, headers=headers, timeout=10)
                time.sleep(self.delay)
                
                if response.status_code != 200:
                    print(f"Failed to fetch {self.current_url}: Status Code {response.status_code}")
                    self.failed_count += 1
                    continue
                content_type = response.headers.get("Content-Type", "")
                if "text/html" not in content_type:
                    print(f"Skipping non-HTML Content-Type: {content_type}")
                    continue
                soup = BeautifulSoup(response.text, "html.parser")
                title = soup.title.string.strip() if soup.title else self.current_url
                cleaned_text = self.clean_text(response.text)
            
                if cleaned_text:
                    self.save_page(self.current_url, title, cleaned_text)
                    self.scraped_count += 1
                else:
                    print(f"Skipped page (empty content): {self.current_url}")
                links = self.get_links(response.text, self.current_url)
                for link in links:
                    if link not in self.visited and link not in self.to_visit:
                        self.to_visit.append(link)
                        
            except Exception as e:
                print(f"Error crawling {self.current_url}: {e}")
                self.failed_count += 1
                time.sleep(self.delay)
                
        self.status = "completed" if self.scraped_count >= self.max_pages or not self.to_visit else "stopped"
        print(f"Crawl finished. Scraped: {self.scraped_count}, Failed: {self.failed_count}, Queue length: {len(self.to_visit)}")
        
        if progress_callback:
            progress_callback({
                "scraped_count": self.scraped_count,
                "max_pages": self.max_pages,
                "current_url": self.current_url,
                "status": self.status
            })

if __name__ == "__main__":
    # Testing crawler briefly
    crawler = DukeCrawler(start_url="https://duke.edu", max_pages=3)
    crawler.start_crawling()
