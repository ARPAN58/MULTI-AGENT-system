# Multi-Agent AI System: Architecture and Implementation Report

This document provides a comprehensive overview of the Multi-Agent AI System, detailing its architecture, agent responsibilities, controller logic, and deployment strategy.

---

## 1. System Architecture

The system is designed around a central **Controller Agent** that routes user queries to a set of specialized agents. This modular architecture allows for easy extension and maintenance.

### Architecture Diagram

```mermaid
graph TD
    subgraph User Interface
        UI[Browser UI]
    end

    subgraph Backend (FastAPI)
        A[Controller Agent] -- Routes to --> B{Specialized Agents}
        B -- PDF Task --> C[PDF RAG Agent]
        B -- ArXiv Task --> D[ArXiv Agent]
        B -- Web Task --> E[Web Search Agent]
    end

    subgraph Data & External Services
        C -- Ingest/Retrieve --> F[ChromaDB Vector Store]
        C -- Synthesize --> G[Google Gemini]
        A -- Routing Logic --> G
        D -- Query --> H[ArXiv API]
        E -- Query --> I[DuckDuckGo/Wikipedia]
    end

    UI -- HTTP Request --> A
    A -- Logs --> Logs[System Logs]
    UI -- Views --> Logs
```

### Core Components

-   **User Interface**: A web-based frontend built with HTML and vanilla JavaScript, allowing users to submit text queries or upload PDFs for analysis.
-   **Backend (FastAPI)**: A Python backend that serves the UI and exposes API endpoints (`/ask`, `/upload_pdf`, `/logs`) to handle user requests.
-   **Controller Agent**: The system's central router. It analyzes incoming queries and dispatches them to the most appropriate specialized agent.
-   **Specialized Agents**:
    -   `PDFRAGAgent`: Implements Retrieval-Augmented Generation. It ingests PDFs by chunking and embedding text into a ChromaDB vector store. For queries, it retrieves relevant passages and uses an LLM to synthesize a final answer.
    -   `ArXivAgent`: Searches the ArXiv academic paper repository via its public API.
    -   `WebSearchAgent`: Performs general web searches using the DuckDuckGo and Wikipedia libraries.
-   **ChromaDB**: A vector database used by the `PDFRAGAgent` to store and efficiently search for semantically similar text chunks.
-   **LLM Service (Google Gemini)**: Used by the `ControllerAgent` for complex routing decisions and by the `PDFRAGAgent` for generating abstractive summaries.

---

## 2. Agent Interfaces and Controller Logic

### Agent Interface

All agents adhere to a common interface by inheriting from a `BaseAgent` class. The core method is:

```python
async def process_query(self, query: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
```

-   `query`: The user's request.
-   `context`: An optional dictionary containing additional data, such as an uploaded file.
-   **Returns**: A dictionary containing the agent's response, execution metadata, and any errors.

### Controller Logic

The `ControllerAgent` uses a hybrid approach for routing:

1.  **Rules-Based Routing (Primary)**: The controller first attempts to match the query against a set of predefined regular expressions for fast and deterministic routing. Examples:
    -   `"(arxiv|paper|research)"` -> `ArXivAgent`
    -   `"(news|latest|what is)"` -> `WebSearchAgent`

2.  **LLM-Based Routing (Fallback)**: If no rule matches, the controller sends the query to a Google Gemini model with a specialized prompt. The prompt instructs the LLM to act as a router, analyze the query's intent, and select the most appropriate agent from a provided list. This provides flexibility for handling complex or ambiguous queries.

3.  **Default Route**: If both rule-based and LLM-based routing fail, the query defaults to the `WebSearchAgent` to ensure a response is always attempted.

---

## 3. Technical Decisions and Trade-offs

-   **ChromaDB vs. FAISS**: We chose **ChromaDB** for its ease of setup and built-in client-server architecture, which simplifies development and persistence. While FAISS can offer higher performance, it is a library that requires more manual implementation for persistence and management.

-   **Abstractive vs. Extractive Summarization**: The `PDFRAGAgent` defaults to **abstractive summarization** using an LLM. This produces high-quality, human-readable summaries. It includes a fallback to a simpler **extractive method** (finding and presenting key sentences) if an LLM is unavailable, ensuring system resilience at the cost of summary quality.

-   **Hybrid Routing**: The controller's hybrid routing logic balances speed and intelligence. Rules are fast and predictable for common queries, while the LLM provides the flexibility to handle a wider range of user intents, albeit with slightly higher latency and cost.

---

## 4. Deployment and Configuration

The application is designed for containerized deployment on platforms like Render or Hugging Face Spaces.

### Deployment Steps

1.  **Environment Variables**: Create a `.env` file or configure environment variables directly on the deployment platform. A `.env.example` file should be provided as a template:
    ```
    # LLM API Keys (at least one is required)
    GOOGLE_AI_API_KEY=your_google_ai_api_key_here
    GROQ_API_KEY=

    # Application Settings
    LOG_LEVEL=INFO
    ```

2.  **Dependencies**: Install all required Python packages using the `requirements.txt` file:
    ```bash
    pip install -r requirements.txt
    ```

3.  **Run Command**: Use `uvicorn` to start the web server. To prevent reload loops, specify the source directories to watch.
    ```bash
    uvicorn backend.main:app --host 0.0.0.0 --port 8001 --reload-dir backend --reload-dir agents
    ```

### Sample PDFs (`NebulaByte` Dialogs)

The five sample PDFs in the `sample_pdfs/` directory were generated by:
1.  Writing hypothetical Q&A dialogs about a fictional tech company called "NebulaByte."
2.  Covering topics such as the company's products, security policies, and team structure.
3.  Formatting these dialogs into simple text documents and saving them as PDFs.

This provides a consistent, domain-specific dataset to demonstrate the `PDFRAGAgent`'s ability to ingest and answer questions about a specific knowledge base.

---

## 5. Safety, Privacy, and Limitations

-   **Privacy**: Uploaded PDFs are processed in memory. The extracted text is stored in the ChromaDB database, but the original PDF files are not saved on the server long-term, minimizing data retention risks.
-   **Security**: The backend implicitly limits upload size through web server defaults (e.g., Starlette's `max_upload_size`). No explicit PII (Personally Identifiable Information) detection is implemented; users should be advised not to upload sensitive documents.
-   **Limitations**:
    -   **LLM Reliability**: The quality of LLM-based routing and summarization depends on the underlying model's capabilities and can sometimes be inconsistent.
    -   **PDF Layouts**: The current text extraction works best on simple, text-based PDFs. It may struggle with complex layouts, tables, or image-heavy documents.
    -   **API Dependencies**: The system's functionality is dependent on the availability and rate limits of external APIs (Google, ArXiv).
