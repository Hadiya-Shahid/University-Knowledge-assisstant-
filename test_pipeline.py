import sys
import unittest
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent))

import config
from crawler import DukeCrawler
from indexer import DukeIndexer

class TestDukeRAGPipeline(unittest.TestCase):
    def test_01_crawler_html_cleaner(self):
        """Test that HTML parsing correctly strips style/scripts and cleans spacing."""
        crawler = DukeCrawler(start_url="https://duke.edu", max_pages=1)
        
        sample_html = """
        <html>
            <head><title>Duke University Test Page</title></head>
            <body>
                <header>
                    <nav><a href="/about">Menu Link</a></nav>
                </header>
                <script>console.log("Ignore me");</script>
                <style>body { color: red; }</style>
                <main id="content">
                    <h1>Welcome to Duke University</h1>
                    <p>Duke is a premier research university located in Durham, North Carolina.</p>
                    <p>It provides undergraduate and graduate degree courses.</p>
                </main>
                <footer>
                    <p>&copy; 2026 Duke University. All rights reserved.</p>
                </footer>
            </body>
        </html>
        """
        
        cleaned = crawler.clean_text(sample_html)
        print("\n--- Cleaned Text Output ---")
        print(cleaned)
        print("---------------------------")
        
        # Verify nav, script, style elements are ignored
        self.assertNotIn("Ignore me", cleaned)
        self.assertNotIn("Menu Link", cleaned)
        self.assertNotIn("All rights reserved", cleaned)
        
        # Verify actual content is extracted
        self.assertIn("Welcome to Duke University", cleaned)
        self.assertIn("Duke is a premier research university", cleaned)

    def test_02_text_chunking(self):
        """Test that the indexer splits long text into sliding window chunks."""
        indexer = DukeIndexer()
        
        # Build text longer than standard chunk size (800 chars)
        long_paragraph = "Duke University details. " * 50
        self.assertTrue(len(long_paragraph) > 1000)
        
        chunks = indexer.split_text(long_paragraph, chunk_size=300, overlap=50)
        print(f"\n--- Split into {len(chunks)} chunks ---")
        for idx, chunk in enumerate(chunks):
            print(f"Chunk {idx+1} (Length: {len(chunk)}): {chunk[:60]}...")
            
        self.assertTrue(len(chunks) > 1)
        for chunk in chunks:
            self.assertTrue(len(chunk) <= 300)

    def test_03_url_validity(self):
        """Test that crawler ignores non-duke and non-html URLs."""
        crawler = DukeCrawler(start_url="https://duke.edu")
        
        # Valid Duke HTML pages
        self.assertTrue(crawler.is_valid_url("https://duke.edu"))
        self.assertTrue(crawler.is_valid_url("https://admissions.duke.edu/apply"))
        self.assertTrue(crawler.is_valid_url("https://trinity.duke.edu/academics"))
        
        # Invalid external links
        self.assertFalse(crawler.is_valid_url("https://google.com"))
        self.assertFalse(crawler.is_valid_url("https://unc.edu"))
        self.assertFalse(crawler.is_valid_url("https://notduke.edu"))
        self.assertFalse(crawler.is_valid_url("file:///etc/passwd"))
        
        # Invalid non-html extensions
        self.assertFalse(crawler.is_valid_url("https://admissions.duke.edu/brochure.pdf"))
        self.assertFalse(crawler.is_valid_url("https://duke.edu/campus-map.png"))
        self.assertFalse(crawler.is_valid_url("https://duke.edu/styles.css"))

    def test_04_clear_index(self):
        """Test that clear_index resets the ChromaDB collection chunk count to 0."""
        indexer = DukeIndexer()
        indexer.clear_index()
        stats = indexer.get_stats()
        self.assertEqual(stats.get("total_chunks"), 0)

if __name__ == "__main__":
    print("Running Duke RAG Pipeline Unit Tests...")
    unittest.main()
