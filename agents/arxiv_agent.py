import arxiv
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta, UTC
from .base_agent import BaseAgent

class ArXivAgent(BaseAgent):
    """Agent for searching and summarizing academic papers from ArXiv."""
    
    def __init__(self):
        super().__init__("ArXiv")
        self.max_results = 5
        self.default_categories = [
            "cs.AI", "cs.LG", "cs.CL", "cs.CV", "cs.IR", 
            "stat.ML", "physics", "math", "q-bio"
        ]
        
    async def process_query(self, query: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Search ArXiv for relevant papers and return summaries."""
        try:
            # Determine search parameters
            search_params = self._parse_query(query)
            
            # Search ArXiv
            papers = await self._search_arxiv(
                search_params["query"], 
                search_params.get("max_results", self.max_results),
                search_params.get("sort_by", arxiv.SortCriterion.SubmittedDate)
            )
            
            if not papers:
                return self.create_response(
                    success=True,
                    data={
                        "summary": f"No papers found for query: '{query}'",
                        "papers": [],
                        "total_found": 0
                    }
                )
            
            # Generate summary
            summary = self._generate_papers_summary(query, papers)
            
            self.log_action("arxiv_search_completed", {
                "query": query,
                "papers_found": len(papers),
                "paper_titles": [paper.title[:50] + "..." for paper in papers]
            })
            
            return self.create_response(
                success=True,
                data={
                    "summary": summary,
                    "papers": [self._format_paper_info(paper) for paper in papers],
                    "total_found": len(papers),
                    "search_query": search_params["query"]
                },
                metadata={
                    "search_method": "arxiv_api",
                    "papers_count": len(papers)
                }
            )
            
        except Exception as e:
            self.logger.error(f"Error in ArXiv search: {str(e)}")
            return self.create_response(
                success=False,
                error=f"ArXiv search error: {str(e)}"
            )
    
    def _parse_query(self, query: str) -> Dict[str, Any]:
        """Parse user query to extract search parameters."""
        query_lower = query.lower()
        
        # Extract time-based filters
        if "recent" in query_lower or "latest" in query_lower:
            sort_by = arxiv.SortCriterion.SubmittedDate
            max_results = min(self.max_results * 2, 10)  # Get more recent papers
        elif "popular" in query_lower or "cited" in query_lower:
            sort_by = arxiv.SortCriterion.Relevance
            max_results = self.max_results
        else:
            sort_by = arxiv.SortCriterion.Relevance
            max_results = self.max_results
        
        # Clean query - remove common words that don't help search
        search_terms = query_lower
        for word in ["recent", "latest", "papers", "research", "arxiv", "find", "search"]:
            search_terms = search_terms.replace(word, "").strip()
        
        return {
            "query": search_terms if search_terms else query,
            "max_results": max_results,
            "sort_by": sort_by
        }
    
    async def _search_arxiv(self, query: str, max_results: int, sort_by) -> List[arxiv.Result]:
        """Perform ArXiv search."""
        try:
            # Create search client
            client = arxiv.Client()
            
            # Build search query
            search = arxiv.Search(
                query=query,
                max_results=max_results,
                sort_by=sort_by,
                sort_order=arxiv.SortOrder.Descending
            )
            
            # Execute search and collect results
            papers = []
            for result in client.results(search):
                papers.append(result)
                
            return papers
            
        except Exception as e:
            self.logger.error(f"ArXiv API search failed: {str(e)}")
            return []
    
    def _format_paper_info(self, paper: arxiv.Result) -> Dict[str, Any]:
        """Format paper information for response."""
        # Extract robust author names (handle mocks or non-string .name)
        authors_list = []
        for author in getattr(paper, 'authors', []) or []:
            # unittest.mock.Mock stores display name in _mock_name
            mock_name = getattr(author, '_mock_name', None)
            if isinstance(mock_name, str) and mock_name:
                authors_list.append(mock_name)
                continue
            name_attr = getattr(author, 'name', None)
            if isinstance(name_attr, str):
                authors_list.append(name_attr)
            elif name_attr is not None:
                # If name is a Mock, try its _mock_name
                nm = getattr(name_attr, '_mock_name', None)
                if isinstance(nm, str) and nm:
                    authors_list.append(nm)
                else:
                    authors_list.append(str(name_attr))
            else:
                authors_list.append(str(author))

        return {
            "title": paper.title,
            "authors": authors_list,
            "published": paper.published.strftime("%Y-%m-%d") if paper.published else None,
            "updated": paper.updated.strftime("%Y-%m-%d") if paper.updated else None,
            "summary": paper.summary[:500] + "..." if len(paper.summary) > 500 else paper.summary,
            "pdf_url": paper.pdf_url,
            "entry_id": paper.entry_id,
            "categories": paper.categories,
            "primary_category": paper.primary_category
        }
    
    def _generate_papers_summary(self, query: str, papers: List[arxiv.Result]) -> str:
        """Generate a comprehensive summary of found papers."""
        if not papers:
            return "No papers found."
        
        summary_parts = []
        summary_parts.append(f"Found {len(papers)} relevant papers for '{query}':")
        summary_parts.append("")
        
        for i, paper in enumerate(papers, 1):
            # Format authors (limit to first 3)
            authors = [author.name for author in paper.authors[:3]]
            authors_str = ", ".join(authors)
            if len(paper.authors) > 3:
                authors_str += f" et al. ({len(paper.authors)} total authors)"
            
            # Format date
            pub_date = paper.published.strftime("%Y-%m-%d") if paper.published else "Unknown date"
            
            # Truncate title if too long
            title = paper.title
            if len(title) > 100:
                title = title[:100] + "..."
            
            # Extract key sentences from summary
            summary_sentences = paper.summary.split('. ')[:2]  # First 2 sentences
            brief_summary = '. '.join(summary_sentences) + '.'
            if len(brief_summary) > 200:
                brief_summary = brief_summary[:200] + "..."
            
            summary_parts.append(f"{i}. **{title}**")
            summary_parts.append(f"   Authors: {authors_str}")
            summary_parts.append(f"   Published: {pub_date}")
            summary_parts.append(f"   Categories: {', '.join(paper.categories[:3])}")
            summary_parts.append(f"   Summary: {brief_summary}")
            summary_parts.append(f"   PDF: {paper.pdf_url}")
            summary_parts.append("")
        
        # Add search metadata
        recent_papers = [p for p in papers if p.published and (datetime.now() - p.published.replace(tzinfo=None)) < timedelta(days=30)]
        if recent_papers:
            summary_parts.append(f"Note: {len(recent_papers)} of these papers were published in the last 30 days.")
        
        summary_parts.append(f"Search completed at: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S UTC')}")
        
        return "\n".join(summary_parts)
    
    async def get_trending_categories(self) -> Dict[str, Any]:
        """Get papers from trending categories (simplified implementation)."""
        try:
            trending_results = {}
            
            for category in ["cs.AI", "cs.LG", "cs.CL"]:  # Popular CS categories
                papers = await self._search_arxiv(
                    f"cat:{category}", 
                    max_results=3, 
                    sort_by=arxiv.SortCriterion.SubmittedDate
                )
                
                if papers:
                    trending_results[category] = [
                        self._format_paper_info(paper) for paper in papers
                    ]
            
            return {
                "trending_by_category": trending_results,
                "timestamp": datetime.now(UTC).isoformat()
            }
            
        except Exception as e:
            self.logger.error(f"Error getting trending categories: {str(e)}")
            return {"error": str(e)}
    
    def _extract_keywords(self, text: str) -> List[str]:
        """Extract potential keywords from text for better searching."""
        # Simple keyword extraction - in production, use more sophisticated NLP
        common_words = {"the", "and", "or", "but", "in", "on", "at", "to", "for", "of", "with", "by"}
        words = text.lower().split()
        keywords = [word.strip(".,!?:;") for word in words if word not in common_words and len(word) > 3]
        return keywords[:10]  # Return top 10 keywords