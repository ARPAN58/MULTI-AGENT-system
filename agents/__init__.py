"""
Multi-Agent System Agents Package

This package contains all the specialized agents for the multi-agent system:
- BaseAgent: Abstract base class for all agents
- ControllerAgent: Routes queries to appropriate specialized agents  
- PDFRAGAgent: Processes PDFs and performs retrieval-augmented generation
- WebSearchAgent: Performs real-time web searches
- ArXivAgent: Searches and summarizes academic papers from ArXiv
"""

from .base_agent import BaseAgent
from .controller_agent import ControllerAgent
from .pdf_rag_agent import PDFRAGAgent
from .web_search_agent import WebSearchAgent
from .arxiv_agent import ArXivAgent

__all__ = [
    "BaseAgent",
    "ControllerAgent", 
    "PDFRAGAgent",
    "WebSearchAgent",
    "ArXivAgent"
]