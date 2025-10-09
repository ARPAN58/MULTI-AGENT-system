import os
import logging
import tempfile
from datetime import datetime, UTC
from typing import Dict, List, Any, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import aiofiles
from dotenv import load_dotenv

# --- Import agents ---
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from agents import ControllerAgent, PDFRAGAgent, WebSearchAgent, ArXivAgent

# --- Load environment variables ---
load_dotenv()

# --- Paths ---
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LOG_DIR = os.path.join(PROJECT_ROOT, "logs")
FRONTEND_DIR = os.path.join(PROJECT_ROOT, "frontend")

# --- Logging setup ---
os.makedirs(LOG_DIR, exist_ok=True)
logging.basicConfig(
    level=getattr(logging, os.getenv("LOG_LEVEL", "INFO")),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, 'app.log')),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# --- Global Agents Dictionary ---
agents = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown management."""
    logger.info("Initializing agents...")
    try:
        agents["controller"] = ControllerAgent()
        agents["pdf_rag"] = PDFRAGAgent(persist_directory=os.getenv("CHROMA_PERSIST_DIRECTORY", "./chroma_db"))
        agents["web_search"] = WebSearchAgent()
        agents["arxiv"] = ArXivAgent()
        logger.info("All agents initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize agents: {str(e)}")
        raise

    yield
    logger.info("Shutting down application...")

# --- FastAPI App ---
app = FastAPI(
    title="Multi-Agent AI System",
    description="A dynamic multi-agent system that routes queries to specialized agents",
    version="1.0.0",
    lifespan=lifespan
)

# --- CORS ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Models ---
class QueryRequest(BaseModel):
    query: str
    context: Optional[Dict[str, Any]] = None

class QueryResponse(BaseModel):
    success: bool
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    agents_used: List[str] = []
    routing_explanation: Optional[str] = None
    execution_time: Optional[float] = None

# --- In-memory logs ---
request_logs: List[Dict[str, Any]] = []

def log_request(request_data: Dict[str, Any]):
    """Store log in memory for traceability."""
    request_logs.append({
        **request_data,
        "timestamp": datetime.now(UTC).isoformat()
    })
    if len(request_logs) > 1000:
        request_logs.pop(0)

# --- Routes ---

@app.get("/")
async def root():
    return {
        "status": "healthy",
        "message": "Multi-Agent AI System is running",
        "agents_available": list(agents.keys()),
        "timestamp": datetime.now(UTC).isoformat()
    }

@app.get("/ui")
async def ui_redirect():
    """Convenience route to open the frontend UI."""
    return RedirectResponse(url="/static/index.html")

@app.post("/ask", response_model=QueryResponse)
async def ask_question(request: QueryRequest):
    """Process query through controller or manual agent."""
    start_time = datetime.now(UTC)

    try:
        logger.info(f"Processing query: {request.query[:100]}...")
        controller = agents["controller"]

        # --- Step 1: Manual agent override ---
        manual_agent = None
        if request.context and "agent" in request.context:
            manual_agent = request.context["agent"]
            logger.info(f"Manual override detected for agent: {manual_agent}")

        if manual_agent and manual_agent in agents:
            routing_decision = {
                "agents": [manual_agent],
                "reasoning": f"Manual override in context: agent='{manual_agent}'",
                "confidence": 1.0,
                "method": "manual_override"
            }
            agents_to_use = [manual_agent]
        else:
            # --- Step 2: Controller-based routing ---
            routing_response = await controller.process_query(request.query, request.context)
            if not routing_response["success"]:
                raise HTTPException(status_code=500, detail=routing_response["error"])

            routing_decision = routing_response["data"]
            agents_to_use = routing_decision.get("agents", ["web_search"])

        # --- Step 3: Normalize agent names ---
        normalized_agents = []
        for name in agents_to_use:
            if name in agents:
                normalized_agents.append(name)
            elif name == "pdf_rag_agent":
                normalized_agents.append("pdf_rag")
            elif name == "arxiv_agent":
                normalized_agents.append("arxiv")
            elif name == "web_search_agent":
                normalized_agents.append("web_search")
            else:
                logger.warning(f"Unknown agent in routing: {name}")

        if not normalized_agents:
            normalized_agents = ["web_search"]

        # --- Step 4: Execute selected agents ---
        agent_responses = {}
        for agent_name in normalized_agents:
            if agent_name in agents:
                agent = agents[agent_name]
                agent_responses[agent_name] = await agent.process_query(request.query, request.context)
            else:
                agent_responses[agent_name] = {"success": False, "error": "Agent not found"}

        # --- Step 5: Combine responses ---
        final_response = await _synthesize_responses(request.query, agent_responses, routing_decision)
        execution_time = (datetime.now(UTC) - start_time).total_seconds()

        log_request({
            "query": request.query,
            "agents_used": normalized_agents,
            "routing_decision": routing_decision,
            "execution_time": execution_time,
            "success": True
        })

        return QueryResponse(
            success=True,
            data=final_response,
            agents_used=normalized_agents,
            routing_explanation=controller.get_routing_explanation(request.query, routing_decision),
            execution_time=execution_time
        )

    except Exception as e:
        logger.error(f"Error processing query: {str(e)}")
        execution_time = (datetime.now(UTC) - start_time).total_seconds()

        log_request({
            "query": request.query,
            "error": str(e),
            "execution_time": execution_time,
            "success": False
        })

        raise HTTPException(status_code=500, detail=str(e))

@app.post("/upload_pdf")
async def upload_pdf(file: UploadFile = File(...), query: str = Form(...)):
    """Handle PDF upload and analysis."""
    start_time = datetime.now(UTC)

    try:
        if not file.filename.lower().endswith('.pdf'):
            raise HTTPException(status_code=400, detail="Only PDF files are allowed")

        max_size_mb = int(os.getenv("MAX_FILE_SIZE_MB", 10))
        content = await file.read()

        if len(content) > max_size_mb * 1024 * 1024:
            raise HTTPException(status_code=400, detail=f"File too large. Max size {max_size_mb}MB")

        temp_file_path = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as temp_file:
                temp_file.write(content)
                temp_file.flush()
                temp_file_path = temp_file.name

            # Process the PDF after the file is closed
            pdf_agent = agents["pdf_rag"]
            context = {"pdf_file": temp_file_path, "has_pdf_upload": True}
            response = await pdf_agent.process_query(query, context)

        finally:
            # Clean up the temporary file
            if temp_file_path and os.path.exists(temp_file_path):
                try:
                    os.unlink(temp_file_path)
                except OSError as e:
                    logger.warning(f"Could not delete temporary file {temp_file_path}: {e}")
                    # Try to delete it later in a background task if needed

        execution_time = (datetime.now(UTC) - start_time).total_seconds()
        log_request({
            "query": query,
            "file_name": file.filename,
            "agents_used": ["pdf_rag"],
            "execution_time": execution_time,
            "success": response["success"]
        })

        return QueryResponse(
            success=response["success"],
            data=response.get("data"),
            error=response.get("error"),
            agents_used=["pdf_rag"],
            routing_explanation="PDF uploaded - automatically routed to PDF RAG agent",
            execution_time=execution_time
        )

    except Exception as e:
        logger.error(f"Error processing PDF upload: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/logs")
async def get_logs(limit: int = 50):
    """Retrieve recent logs."""
    recent = request_logs[-limit:] if limit > 0 else request_logs
    return {"logs": recent, "total_logs": len(request_logs), "retrieved": len(recent)}

@app.get("/status")
async def get_status():
    """Get agent and system status."""
    try:
        status = {
            "system_status": "operational",
            "agents": {},
            "request_count": len(request_logs),
            "uptime": datetime.now(UTC).isoformat()
        }

        for name, agent in agents.items():
            if name == "pdf_rag":
                try:
                    collection_info = agent.get_collection_info() if hasattr(agent, 'get_collection_info') else "in-memory collection"
                    status["agents"][name] = {"status": "active", "collection_info": collection_info}
                except Exception as e:
                    status["agents"][name] = {"status": "active", "collection_info": f"error: {str(e)}"}
            else:
                status["agents"][name] = {"status": "active", "name": getattr(agent, 'name', name)}

        return status
    except Exception as e:
        logger.error(f"Status error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# --- Combine responses ---
async def _synthesize_responses(query: str, agent_responses: Dict[str, Dict[str, Any]], routing_decision: Dict[str, Any]) -> Dict[str, Any]:
    successful = {n: r for n, r in agent_responses.items() if r.get("success")}
    if not successful:
        return {
            "final_answer": "I apologize, but all selected agents failed to respond.",
            "individual_responses": agent_responses,
            "routing_decision": routing_decision
        }

    if len(successful) == 1:
        name, res = next(iter(successful.items()))
        return {
            "final_answer": res["data"].get("response") or res["data"].get("summary", "Response received but no content available"),
            "primary_agent": name,
            "individual_responses": {name: res},
            "routing_decision": routing_decision
        }

    parts = [f"Based on multiple sources, here's what I found for '{query}':"]
    for name, res in successful.items():
        content = res.get("data", {}).get("response") or res.get("data", {}).get("summary", "")
        if content:
            parts.append(f"\n**From {name.replace('_', ' ').title()} Agent:**")
            parts.append(content[:500] + "..." if len(content) > 500 else content)

    return {
        "final_answer": "\n".join(parts),
        "agents_used": list(successful.keys()),
        "individual_responses": successful,
        "routing_decision": routing_decision
    }

# --- Serve static frontend ---
if os.path.isdir(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR, html=True), name="static")
else:
    logger.warning(f"Frontend directory not found at {FRONTEND_DIR}. Skipping /static mount.")

if __name__ == "__main__":
    import uvicorn
    os.makedirs("logs", exist_ok=True)
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8000)), reload=True)
