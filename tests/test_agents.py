"""
Test suite for multi-agent system agents.
"""

import pytest
import asyncio
import os
import tempfile
from unittest.mock import Mock, patch, AsyncMock
import sys

# Add parent directory to path to import agents
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from agents import ControllerAgent, PDFRAGAgent, WebSearchAgent, ArXivAgent

class TestControllerAgent:
    """Test the Controller Agent routing functionality."""
    
    @pytest.fixture
    def controller(self):
        """Create a controller agent instance."""
        return ControllerAgent()
    
    @pytest.mark.asyncio
    async def test_rule_based_routing_pdf(self, controller):
        """Test rule-based routing for PDF queries."""
        query = "summarize this pdf document"
        result = controller._rule_based_routing(query)
        assert "pdf_rag" in result
    
    @pytest.mark.asyncio
    async def test_rule_based_routing_arxiv(self, controller):
        """Test rule-based routing for ArXiv queries."""
        query = "recent machine learning papers on arxiv"
        result = controller._rule_based_routing(query)
        assert "arxiv" in result
    
    @pytest.mark.asyncio
    async def test_rule_based_routing_web_search(self, controller):
        """Test rule-based routing for web search queries."""
        query = "latest news about artificial intelligence"
        result = controller._rule_based_routing(query)
        assert "web_search" in result
    
    @pytest.mark.asyncio
    async def test_process_query_success(self, controller):
        """Test successful query processing."""
        query = "test query"
        result = await controller.process_query(query)
        
        assert result["success"] is True
        assert "data" in result
        assert "agents" in result["data"]
    
    @pytest.mark.asyncio
    async def test_context_aware_routing(self, controller):
        """Test context-aware routing with PDF upload."""
        query = "summarize this"
        context = {"has_pdf_upload": True}
        
        routing_decision = await controller._analyze_and_route(query, context)
        
        assert "pdf_rag" in routing_decision["agents"]
        assert routing_decision["method"] == "context_aware"

class TestPDFRAGAgent:
    """Test the PDF RAG Agent functionality."""
    
    @pytest.fixture
    def pdf_agent(self):
        """Create a PDF RAG agent instance."""
        return PDFRAGAgent(persist_directory=tempfile.mkdtemp())
    
    def test_split_text_into_chunks(self, pdf_agent):
        """Test text chunking functionality."""
        text = " ".join(["word"] * 1000)  # 1000 words
        chunks = pdf_agent._split_text_into_chunks(text)
        
        assert len(chunks) > 1
        assert all(len(chunk.split()) <= pdf_agent.chunk_size for chunk in chunks)
    
    @pytest.mark.asyncio
    async def test_query_empty_collection(self, pdf_agent):
        """Test querying empty document collection."""
        query = "test query"
        result = await pdf_agent._query_documents(query)
        
        assert result["success"] is True
        assert "No relevant documents found" in result["data"]["response"]
    
    def test_collection_info(self, pdf_agent):
        """Test getting collection information."""
        info = pdf_agent.get_collection_info()
        assert "total_chunks" in info
        assert info["total_chunks"] == 0  # Empty collection

class TestWebSearchAgent:
    """Test the Web Search Agent functionality."""
    
    @pytest.fixture
    def web_agent(self):
        """Create a web search agent instance."""
        return WebSearchAgent()
    
    @pytest.mark.asyncio
    async def test_duckduckgo_search_mock(self, web_agent):
        """Test DuckDuckGo search with mock."""
        with patch.object(web_agent, '_ddg_search_sync') as mock_search:
            mock_search.return_value = [
                {
                    "title": "Test Result",
                    "snippet": "Test snippet",
                    "url": "https://example.com",
                    "source": "DuckDuckGo"
                }
            ]
            
            results = await web_agent._duckduckgo_search("test query")
            assert len(results) == 1
            assert results[0]["title"] == "Test Result"
    
    def test_generate_search_summary(self, web_agent):
        """Test search result summary generation."""
        results = [
            {
                "title": "Test Result",
                "snippet": "This is a test snippet",
                "url": "https://example.com"
            }
        ]
        
        summary = web_agent._generate_search_summary("test query", results)
        assert "test query" in summary.lower()
        assert "Test Result" in summary
    
    @pytest.mark.asyncio
    async def test_process_query_no_results(self, web_agent):
        """Test processing query with no search results."""
        with patch.object(web_agent, '_duckduckgo_search') as mock_search:
            mock_search.return_value = []
            
            result = await web_agent.process_query("test query")
            assert result["success"] is False
            assert "No search results found" in result["error"]

class TestArXivAgent:
    """Test the ArXiv Agent functionality."""
    
    @pytest.fixture
    def arxiv_agent(self):
        """Create an ArXiv agent instance."""
        return ArXivAgent()
    
    def test_parse_query_recent(self, arxiv_agent):
        """Test query parsing for recent papers."""
        query = "recent machine learning papers"
        params = arxiv_agent._parse_query(query)
        
        assert "machine learning" in params["query"]
        assert params["max_results"] > arxiv_agent.max_results
    
    def test_parse_query_normal(self, arxiv_agent):
        """Test query parsing for normal queries."""
        query = "neural networks optimization"
        params = arxiv_agent._parse_query(query)
        
        assert params["query"] == "neural networks optimization"
        assert params["max_results"] == arxiv_agent.max_results
    
    @pytest.mark.asyncio
    async def test_search_arxiv_mock(self, arxiv_agent):
        """Test ArXiv search with mock."""
        with patch('arxiv.Client') as mock_client:
            # Mock arxiv search result
            mock_result = Mock()
            mock_result.title = "Test Paper"
            mock_result.authors = [Mock(name="John Doe")]
            mock_result.published = None
            mock_result.summary = "Test abstract"
            mock_result.pdf_url = "https://arxiv.org/pdf/test.pdf"
            mock_result.entry_id = "test-id"
            mock_result.categories = ["cs.AI"]
            mock_result.primary_category = "cs.AI"
            
            mock_client.return_value.results.return_value = [mock_result]
            
            results = await arxiv_agent._search_arxiv("test query", 5, None)
            assert len(results) == 1
            assert results[0].title == "Test Paper"
    
    def test_format_paper_info(self, arxiv_agent):
        """Test paper information formatting."""
        # Mock paper result
        mock_paper = Mock()
        mock_paper.title = "Test Paper Title"
        mock_paper.authors = [Mock(name="Jane Doe"), Mock(name="John Smith")]
        mock_paper.published = None
        mock_paper.updated = None
        mock_paper.summary = "This is a test abstract"
        mock_paper.pdf_url = "https://arxiv.org/pdf/test.pdf"
        mock_paper.entry_id = "test-entry-id"
        mock_paper.categories = ["cs.AI", "cs.LG"]
        mock_paper.primary_category = "cs.AI"
        
        formatted = arxiv_agent._format_paper_info(mock_paper)
        
        assert formatted["title"] == "Test Paper Title"
        assert len(formatted["authors"]) == 2
        assert "Jane Doe" in formatted["authors"]
        assert formatted["categories"] == ["cs.AI", "cs.LG"]

class TestAgentBase:
    """Test base agent functionality."""
    
    @pytest.mark.asyncio
    async def test_create_response_success(self):
        """Test successful response creation."""
        from agents.base_agent import BaseAgent
        
        # Create a concrete implementation for testing
        class TestAgent(BaseAgent):
            async def process_query(self, query, context=None):
                return self.create_response(True, data="test", metadata={"test": True})
        
        agent = TestAgent("test")
        response = agent.create_response(
            success=True,
            data={"result": "test"},
            metadata={"query_length": 10}
        )
        
        assert response["success"] is True
        assert response["data"]["result"] == "test"
        assert response["metadata"]["query_length"] == 10
        assert "timestamp" in response
    
    @pytest.mark.asyncio
    async def test_create_response_error(self):
        """Test error response creation."""
        from agents.base_agent import BaseAgent
        
        class TestAgent(BaseAgent):
            async def process_query(self, query, context=None):
                return self.create_response(False, error="Test error")
        
        agent = TestAgent("test")
        response = agent.create_response(
            success=False,
            error="Test error message"
        )
        
        assert response["success"] is False
        assert response["error"] == "Test error message"
        assert response["data"] is None

@pytest.mark.integration
class TestAgentIntegration:
    """Integration tests for agent interactions."""
    
    @pytest.mark.asyncio
    async def test_controller_with_web_search(self):
        """Test controller routing to web search agent."""
        controller = ControllerAgent()
        
        # Test routing decision for web search query
        query = "current events in technology"
        result = await controller.process_query(query)
        
        assert result["success"] is True
        routing_decision = result["data"]
        assert "web_search" in routing_decision.get("agents", [])
    
    @pytest.mark.asyncio
    async def test_controller_with_arxiv(self):
        """Test controller routing to ArXiv agent."""
        controller = ControllerAgent()
        
        # Test routing decision for ArXiv query
        query = "recent papers on neural networks"
        result = await controller.process_query(query)
        
        assert result["success"] is True
        routing_decision = result["data"]
        assert "arxiv" in routing_decision.get("agents", [])

if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"])