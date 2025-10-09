import os
import asyncio
from typing import Dict, List, Any, Optional
import requests
from datetime import datetime, UTC
from .base_agent import BaseAgent

class WebSearchAgent(BaseAgent):
    """Agent for performing real-time web searches and summarizing results."""
    
    def __init__(self):
        super().__init__("WebSearch")
        self.max_results = 5
        self.timeout = 10
        self.serpapi_key = os.getenv("SERPAPI_KEY")
        
    async def process_query(self, query: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Perform web search and return summarized results."""
        try:
            # Perform search using DuckDuckGo as primary method
            search_results = await self._duckduckgo_search(query)
            
            # Fallback to SerpAPI if available and DDG fails
            if not search_results and self.serpapi_key:
                search_results = await self._serpapi_search(query)
            
            if not search_results:
                return self.create_response(
                    success=False,
                    error="No search results found"
                )
            
            # Generate summary
            summary = self._generate_search_summary(query, search_results)
            
            self.log_action("web_search_completed", {
                "query": query,
                "results_count": len(search_results),
                "sources": [result.get("title", "")[:50] for result in search_results]
            })
            
            return self.create_response(
                success=True,
                data={
                    "summary": summary,
                    "results": search_results,
                    "query": query
                },
                metadata={
                    "search_method": "duckduckgo",
                    "results_count": len(search_results)
                }
            )
            
        except Exception as e:
            self.logger.error(f"Error in web search: {str(e)}")
            return self.create_response(
                success=False,
                error=f"Web search error: {str(e)}"
            )
    
    async def _duckduckgo_search(self, query: str) -> List[Dict[str, Any]]:
        """Perform search using DuckDuckGo."""
        try:
            # Run DuckDuckGo search in a separate thread to avoid blocking
            loop = asyncio.get_event_loop()
            results = await loop.run_in_executor(
                None, 
                self._ddg_search_sync, 
                query
            )
            
            return results
            
        except Exception as e:
            self.logger.error(f"DuckDuckGo search failed: {str(e)}")
            return []
    
    def _ddg_search_sync(self, query: str) -> List[Dict[str, Any]]:
        """Synchronous DuckDuckGo search."""
        try:
            # Lazy import ddgs to avoid hard dependency at import time
            try:
                from ddgs import DDGS  # type: ignore
            except Exception as e:
                self.logger.warning(f"ddgs not available: {e}")
                return []

            with DDGS() as ddgs:
                results = []
                ddgs_results = ddgs.text(query, max_results=self.max_results, region='us-en', safesearch='moderate')
                
                for result in ddgs_results:
                    results.append({
                        "title": result.get("title", ""),
                        "snippet": result.get("body", ""),
                        "url": result.get("href", ""),
                        "source": "DuckDuckGo"
                    })
                
                return results
                
        except Exception as e:
            self.logger.error(f"DuckDuckGo sync search failed: {str(e)}")
            return []
    
    async def _serpapi_search(self, query: str) -> List[Dict[str, Any]]:
        """Perform search using SerpAPI (if API key available)."""
        if not self.serpapi_key:
            return []
        
        try:
            params = {
                "q": query,
                "api_key": self.serpapi_key,
                "engine": "google",
                "num": self.max_results
            }
            
            response = requests.get("https://serpapi.com/search", params=params, timeout=self.timeout)
            response.raise_for_status()
            
            data = response.json()
            results = []
            
            # Parse organic results
            organic_results = data.get("organic_results", [])
            for result in organic_results:
                results.append({
                    "title": result.get("title", ""),
                    "snippet": result.get("snippet", ""),
                    "url": result.get("link", ""),
                    "source": "Google (SerpAPI)"
                })
            
            return results
            
        except Exception as e:
            self.logger.error(f"SerpAPI search failed: {str(e)}")
            return []
    
    def _generate_search_summary(self, query: str, results: List[Dict[str, Any]]) -> str:
        """Generate a summary of search results."""
        if not results:
            return "No search results found."
        
        summary_parts = []
        summary_parts.append(f"Search results for '{query}' (found {len(results)} results):")
        summary_parts.append("")
        
        for i, result in enumerate(results, 1):
            title = result.get("title", "No title")
            snippet = result.get("snippet", "No description available")
            url = result.get("url", "")
            
            # Truncate long snippets
            if len(snippet) > 200:
                snippet = snippet[:200] + "..."
            
            summary_parts.append(f"{i}. **{title}**")
            summary_parts.append(f"   {snippet}")
            if url:
                summary_parts.append(f"   Source: {url}")
            summary_parts.append("")
        
        # Add timestamp
        summary_parts.append(f"Search performed at: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S UTC')}")
        
        return "\n".join(summary_parts)
    
    async def get_trending_topics(self) -> Dict[str, Any]:
        """Get trending topics (simplified implementation)."""
        try:
            # Search for trending keywords
            trending_queries = ["breaking news", "trending now", "latest news"]
            
            all_results = []
            for query in trending_queries:
                results = await self._duckduckgo_search(f"{query} today")
                all_results.extend(results[:2])  # Take top 2 from each
            
            return {
                "trending_topics": all_results,
                "timestamp": datetime.now(UTC).isoformat()
            }
            
        except Exception as e:
            self.logger.error(f"Error getting trending topics: {str(e)}")
            return {"error": str(e)}
    
    def _extract_key_info(self, text: str, max_sentences: int = 3) -> str:
        """Extract key information from text by taking first few sentences."""
        sentences = text.split('. ')
        key_sentences = sentences[:max_sentences]
        return '. '.join(key_sentences) + ('.' if key_sentences else '')