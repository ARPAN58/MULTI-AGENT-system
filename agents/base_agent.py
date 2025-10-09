from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional
from datetime import datetime, UTC
import logging

class BaseAgent(ABC):
    """Base class for all agents in the multi-agent system."""
    
    def __init__(self, name: str):
        self.name = name
        self.logger = logging.getLogger(f"agent.{name}")
        
    @abstractmethod
    async def process_query(self, query: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Process a query and return results with metadata."""
        pass
    
    def create_response(self, success: bool, data: Any = None, error: str = None, 
                       metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Create a standardized response format."""
        response = {
            "agent": self.name,
            "success": success,
        "timestamp": datetime.now(UTC).isoformat(),
            "data": data,
            "error": error,
            "metadata": metadata or {}
        }
        return response
    
    def log_action(self, action: str, details: Dict[str, Any]):
        """Log agent actions for traceability."""
        self.logger.info(f"{action}: {details}")