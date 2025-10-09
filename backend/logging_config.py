"""
Enhanced logging configuration for the multi-agent system.
Provides comprehensive traceability of all system operations.
"""

import os
import json
import logging
import logging.handlers
from datetime import datetime, UTC
from typing import Dict, Any, Optional
from pythonjsonlogger import jsonlogger

class MultiAgentFormatter(jsonlogger.JsonFormatter):
    """Custom JSON formatter for multi-agent system logs."""
    
    def add_fields(self, log_record, record, message_dict):
        super(MultiAgentFormatter, self).add_fields(log_record, record, message_dict)
        
        # Add timestamp
        log_record['timestamp'] = datetime.now(UTC).isoformat()
        
        # Add service information
        log_record['service'] = 'multi-agent-system'
        log_record['version'] = '1.0.0'
        
        # Add log level
        log_record['level'] = record.levelname
        
        # Add module information
        log_record['module'] = record.name
        
        # Add request ID if available (for correlation)
        if hasattr(record, 'request_id'):
            log_record['request_id'] = record.request_id

class StructuredLogger:
    """Structured logger for multi-agent system operations."""
    
    def __init__(self, name: str):
        self.logger = logging.getLogger(name)
        self.setup_logging()
    
    def setup_logging(self):
        """Setup structured logging configuration."""
        
        # Create logs directory if it doesn't exist
        os.makedirs('logs', exist_ok=True)
        
        # Clear existing handlers
        self.logger.handlers.clear()
        
        # Set log level
        log_level = getattr(logging, os.getenv('LOG_LEVEL', 'INFO').upper())
        self.logger.setLevel(log_level)
        
        # JSON formatter for structured logging
        json_formatter = MultiAgentFormatter(
            '%(timestamp)s %(level)s %(module)s %(message)s'
        )
        
        # Console handler with JSON format
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(json_formatter)
        self.logger.addHandler(console_handler)
        
        # File handler with rotation
        file_handler = logging.handlers.RotatingFileHandler(
            'logs/multi-agent-system.log',
            maxBytes=10*1024*1024,  # 10MB
            backupCount=10
        )
        file_handler.setFormatter(json_formatter)
        self.logger.addHandler(file_handler)
        
        # Separate file for errors
        error_handler = logging.handlers.RotatingFileHandler(
            'logs/errors.log',
            maxBytes=5*1024*1024,  # 5MB
            backupCount=5
        )
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(json_formatter)
        self.logger.addHandler(error_handler)
        
        # Audit log for important operations
        audit_handler = logging.handlers.RotatingFileHandler(
            'logs/audit.log',
            maxBytes=10*1024*1024,  # 10MB
            backupCount=20
        )
        audit_formatter = MultiAgentFormatter(
            '%(timestamp)s %(level)s %(module)s %(message)s %(user)s %(action)s %(resource)s'
        )
        audit_handler.setFormatter(audit_formatter)
        
        # Create audit logger
        self.audit_logger = logging.getLogger(f"{self.logger.name}.audit")
        self.audit_logger.addHandler(audit_handler)
        self.audit_logger.setLevel(logging.INFO)
    
    def log_request_start(self, request_id: str, query: str, user_id: str = None, 
                         context: Dict[str, Any] = None):
        """Log the start of a request."""
        self.logger.info(
            "Request started",
            extra={
                'request_id': request_id,
                'event_type': 'request_start',
                'query': query[:200],  # Truncate long queries
                'user_id': user_id,
                'context': context,
                'query_length': len(query)
            }
        )
    
    def log_routing_decision(self, request_id: str, query: str, routing_decision: Dict[str, Any]):
        """Log controller routing decisions."""
        self.logger.info(
            "Routing decision made",
            extra={
                'request_id': request_id,
                'event_type': 'routing_decision',
                'query': query[:200],
                'agents_selected': routing_decision.get('agents', []),
                'routing_method': routing_decision.get('method'),
                'confidence': routing_decision.get('confidence'),
                'reasoning': routing_decision.get('reasoning', '')[:500]
            }
        )
    
    def log_agent_execution(self, request_id: str, agent_name: str, query: str, 
                           success: bool, execution_time: float, error: str = None,
                           metadata: Dict[str, Any] = None):
        """Log agent execution details."""
        log_data = {
            'request_id': request_id,
            'event_type': 'agent_execution',
            'agent_name': agent_name,
            'query': query[:200],
            'success': success,
            'execution_time': execution_time,
            'metadata': metadata or {}
        }
        
        if error:
            log_data['error'] = error
            self.logger.error("Agent execution failed", extra=log_data)
        else:
            self.logger.info("Agent execution completed", extra=log_data)
    
    def log_pdf_upload(self, request_id: str, filename: str, file_size: int, 
                      processing_time: float, chunks_created: int, success: bool):
        """Log PDF upload and processing."""
        self.logger.info(
            "PDF processed",
            extra={
                'request_id': request_id,
                'event_type': 'pdf_upload',
                'filename': filename,
                'file_size_bytes': file_size,
                'processing_time': processing_time,
                'chunks_created': chunks_created,
                'success': success
            }
        )
        
        # Audit log for file uploads
        self.audit_logger.info(
            "File uploaded",
            extra={
                'request_id': request_id,
                'action': 'file_upload',
                'resource': filename,
                'file_size': file_size,
                'success': success
            }
        )
    
    def log_vector_db_operation(self, request_id: str, operation: str, collection: str,
                               documents_count: int, query: str = None, results_count: int = None):
        """Log vector database operations."""
        log_data = {
            'request_id': request_id,
            'event_type': 'vector_db_operation',
            'operation': operation,  # 'add', 'query', 'delete'
            'collection': collection,
            'documents_count': documents_count
        }
        
        if query:
            log_data['search_query'] = query[:200]
        if results_count is not None:
            log_data['results_count'] = results_count
            
        self.logger.info("Vector DB operation", extra=log_data)
    
    def log_web_search(self, request_id: str, query: str, search_provider: str,
                      results_count: int, execution_time: float, success: bool):
        """Log web search operations."""
        self.logger.info(
            "Web search executed",
            extra={
                'request_id': request_id,
                'event_type': 'web_search',
                'query': query[:200],
                'search_provider': search_provider,
                'results_count': results_count,
                'execution_time': execution_time,
                'success': success
            }
        )
    
    def log_arxiv_search(self, request_id: str, query: str, papers_found: int,
                        execution_time: float, success: bool):
        """Log ArXiv search operations."""
        self.logger.info(
            "ArXiv search executed",
            extra={
                'request_id': request_id,
                'event_type': 'arxiv_search',
                'query': query[:200],
                'papers_found': papers_found,
                'execution_time': execution_time,
                'success': success
            }
        )
    
    def log_response_synthesis(self, request_id: str, agent_responses: Dict[str, Any],
                             synthesis_time: float, final_response_length: int):
        """Log response synthesis process."""
        successful_agents = [name for name, resp in agent_responses.items() 
                           if resp.get('success', False)]
        
        self.logger.info(
            "Response synthesized",
            extra={
                'request_id': request_id,
                'event_type': 'response_synthesis',
                'successful_agents': successful_agents,
                'total_agents': len(agent_responses),
                'synthesis_time': synthesis_time,
                'final_response_length': final_response_length
            }
        )
    
    def log_request_completion(self, request_id: str, total_time: float, success: bool,
                             agents_used: list, error: str = None):
        """Log request completion."""
        log_data = {
            'request_id': request_id,
            'event_type': 'request_completion',
            'total_execution_time': total_time,
            'success': success,
            'agents_used': agents_used
        }
        
        if error:
            log_data['error'] = error
            self.logger.error("Request completed with error", extra=log_data)
        else:
            self.logger.info("Request completed successfully", extra=log_data)
    
    def log_security_event(self, event_type: str, severity: str, description: str,
                          user_id: str = None, ip_address: str = None, 
                          additional_data: Dict[str, Any] = None):
        """Log security-related events."""
        log_data = {
            'event_type': 'security_event',
            'security_event_type': event_type,
            'severity': severity,
            'description': description,
            'user_id': user_id,
            'ip_address': ip_address,
            'additional_data': additional_data or {}
        }
        
        if severity in ['HIGH', 'CRITICAL']:
            self.logger.error("Security event", extra=log_data)
        else:
            self.logger.warning("Security event", extra=log_data)
        
        # Always audit security events
        self.audit_logger.warning("Security event", extra=log_data)
    
    def log_performance_metric(self, metric_name: str, value: float, unit: str,
                             additional_tags: Dict[str, str] = None):
        """Log performance metrics."""
        self.logger.info(
            "Performance metric",
            extra={
                'event_type': 'performance_metric',
                'metric_name': metric_name,
                'value': value,
                'unit': unit,
                'tags': additional_tags or {}
            }
        )
    
    def log_system_health(self, component: str, status: str, details: Dict[str, Any] = None):
        """Log system health information."""
        log_level = logging.ERROR if status == 'unhealthy' else logging.INFO
        
        self.logger.log(
            log_level,
            f"System health check: {component}",
            extra={
                'event_type': 'system_health',
                'component': component,
                'status': status,
                'details': details or {}
            }
        )
    
    def log_error(self, error: Exception, request_id: str = None, 
                 additional_context: Dict[str, Any] = None):
        """Log errors with full context."""
        self.logger.error(
            f"Error occurred: {str(error)}",
            extra={
                'request_id': request_id,
                'event_type': 'error',
                'error_type': type(error).__name__,
                'error_message': str(error),
                'additional_context': additional_context or {}
            },
            exc_info=True
        )

# Global logger instance
multi_agent_logger = StructuredLogger('multi-agent-system')

def get_logger(name: str = None) -> StructuredLogger:
    """Get a logger instance."""
    if name:
        return StructuredLogger(name)
    return multi_agent_logger