import os
import tempfile
from typing import Dict, List, Any, Optional
import uuid
from .base_agent import BaseAgent

class _LightEmbedder:
    """Lightweight embedding model using hashing tokens."""
    def __init__(self, dim: int = 384):
        self.dim = dim

    def _embed_text(self, text: str):
        import hashlib, math
        vector = [0.0] * self.dim
        for tok in text.split():
            h = int(hashlib.sha256(tok.encode("utf-8")).hexdigest(), 16)
            vector[h % self.dim] += 1.0
        norm = math.sqrt(sum(v*v for v in vector)) or 1.0
        return [v / norm for v in vector]

    def encode(self, inputs):
        if isinstance(inputs, str):
            inputs = [inputs]
        return [self._embed_text(text) for text in inputs]

class _InMemoryCollection:
    """Fallback collection mimicking minimal ChromaDB behavior."""
    def __init__(self, name: str = "pdf_documents"):
        self.name = name
        self._docs: List[str] = []
        self._metas: List[Dict[str, Any]] = []
        self._ids: List[str] = []
        self._embs: List[List[float]] = []

    def add(self, embeddings: List[List[float]], documents: List[str], metadatas: List[Dict[str, Any]], ids: List[str]):
        self._embs.extend(embeddings)
        self._docs.extend(documents)
        self._metas.extend(metadatas)
        self._ids.extend(ids)

    def count(self) -> int:
        return len(self._docs)

    def query(self, query_embeddings: List[List[float]], n_results: int = 5, where: Dict[str, Any] | None = None):
        import math
        q = query_embeddings[0]
        results = []
        for i, (emb, meta, doc) in enumerate(zip(self._embs, self._metas, self._docs)):
            if where and where.get("doc_id") and meta.get("doc_id") != where.get("doc_id"):
                continue
            # cosine distance = 1 - cosine similarity
            dot = sum(a*b for a, b in zip(q, emb))
            qn = math.sqrt(sum(a*a for a in q)) or 1.0
            en = math.sqrt(sum(a*a for a in emb)) or 1.0
            cos_sim = dot / (qn * en)
            distance = 1 - cos_sim
            results.append((distance, doc, meta))
        results.sort(key=lambda x: x[0])
        top = results[:n_results]
        return {
            'documents': [[doc for _, doc, _ in top]],
            'metadatas': [[meta for _, _, meta in top]],
            'distances': [[dist for dist, _, _ in top]]
        }

class PDFRAGAgent(BaseAgent):
    """Agent for processing PDFs and performing retrieval-augmented generation."""

    def __init__(self, persist_directory: str = "./chroma_db"):
        super().__init__("PDF_RAG")
        self.persist_directory = persist_directory
        self.embedding_model = self._init_embedding_model()
        self.chunk_size = 500
        self.chunk_overlap = 50

        # LLM clients for summarization
        self.groq_client = None
        self.gemini_model = None
        self._init_llm_clients()

        # Initialize vector store (Chroma if available, else in-memory)
        self.collection = None
        try:
            import chromadb  # type: ignore
            self.chroma_client = chromadb.PersistentClient(path=persist_directory)
            self.collection = self.chroma_client.get_or_create_collection(
                name="pdf_documents",
                metadata={"hnsw:space": "cosine"}
            )
            self.logger.info("Using ChromaDB persistent collection for PDF RAG")
        except Exception as e:
            self.logger.warning(f"ChromaDB unavailable, using in-memory collection: {e}")
            self.collection = _InMemoryCollection(name="pdf_documents")

    def _init_llm_clients(self):
        """Initialize LLM clients if API keys are available."""
        if os.getenv("GROQ_API_KEY"):
            try:
                from groq import Groq
                self.groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
                self.logger.info("Groq client initialized for PDFRAGAgent summarization.")
            except ImportError:
                self.logger.warning("Groq SDK not installed. Skipping Groq client initialization.")
            except Exception as e:
                self.logger.error(f"Failed to initialize Groq client: {e}")

        if os.getenv("GOOGLE_AI_API_KEY"):
            try:
                import google.generativeai as genai
                genai.configure(api_key=os.getenv("GOOGLE_AI_API_KEY"))
                self.gemini_model = genai.GenerativeModel('gemini-1.0-pro')
                self.logger.info("Gemini client initialized for PDFRAGAgent summarization.")
            except ImportError:
                self.logger.warning("Google GenAI SDK not installed. Skipping Gemini client initialization.")
            except Exception as e:
                self.logger.error(f"Failed to initialize Gemini client: {e}")

    def _get_active_llm_client(self):
        """Return the first available LLM client, prioritizing Gemini."""
        if self.gemini_model:
            return "gemini"
        if self.groq_client:
            return "groq"
        return None

    async def process_query(self, query: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Process query against indexed PDF documents."""
        try:
            if context and "pdf_file" in context:
                return await self._process_new_pdf(context["pdf_file"], query)
            else:
                return await self._query_documents(query)
        except Exception as e:
            self.logger.error(f"Error in PDF RAG processing: {str(e)}")
            return self.create_response(
                success=False,
                error=f"PDF RAG error: {str(e)}"
            )

    def _init_embedding_model(self):
        """Initialize embedding model with a lightweight fallback.
        If env USE_LIGHT_EMBEDDINGS=1, or SentenceTransformer fails to load,
        use a deterministic hashing-based embedder providing .encode(List[str]) -> List[List[float]].
        """
        use_light = os.getenv("USE_LIGHT_EMBEDDINGS", "0") == "1"
        if not use_light:
            try:
                from sentence_transformers import SentenceTransformer  # type: ignore
                model_name = os.getenv("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")
                return SentenceTransformer(model_name)
            except Exception as e:
                self.logger.warning(f"Falling back to light embeddings due to error: {e}")

        class _LightEmbedder:
            def __init__(self, dim: int = 384):
                self.dim = dim

            def _embed_text(self, text: str):
                # Simple deterministic embedding via hashing tokens
                import hashlib
                vector = [0.0] * self.dim
                tokens = text.split()
                for i, tok in enumerate(tokens):
                    h = int(hashlib.sha256(tok.encode("utf-8")).hexdigest(), 16)
                    idx = h % self.dim
                    vector[idx] += 1.0
                # L2 normalize
                import math
                norm = math.sqrt(sum(v*v for v in vector)) or 1.0
                return [v / norm for v in vector]

            def encode(self, inputs):
                if isinstance(inputs, str):
                    inputs = [inputs]
                return [self._embed_text(text) for text in inputs]

        self.logger.info("Using lightweight hashing embedder for PDF RAG")
        return _LightEmbedder()

    async def _process_new_pdf(self, pdf_file, query: str) -> Dict[str, Any]:
        """Process a new PDF file and answer query about it."""
        try:
            text_chunks = await self._extract_and_chunk_pdf(pdf_file)
            if not text_chunks:
                return self.create_response(success=False, error="Could not extract text from PDF")

            doc_id = str(uuid.uuid4())
            embeddings = self.embedding_model.encode(text_chunks)
            # Ensure list of lists
            embeddings_list = embeddings.tolist() if hasattr(embeddings, 'tolist') else embeddings

            self.collection.add(
                embeddings=embeddings_list,
                documents=text_chunks,
                metadatas=[{
                    "doc_id": doc_id,
                    "chunk_index": i,
                    "source": getattr(pdf_file, 'filename', 'uploaded_pdf')
                } for i in range(len(text_chunks))],
                ids=[f"{doc_id}_chunk_{i}" for i in range(len(text_chunks))]
            )

            relevant_chunks = await self._retrieve_relevant_chunks(query, doc_filter=doc_id)
            summary = await self._generate_response(query, relevant_chunks)

            self.log_action("pdf_processed", {
                "doc_id": doc_id,
                "chunks_created": len(text_chunks),
                "query": query
            })

            return self.create_response(
                success=True,
                data={
                    "response": summary,
                    "relevant_chunks": len(relevant_chunks),
                    "document_id": doc_id,
                    "source": getattr(pdf_file, 'filename', 'uploaded_pdf')
                },
                metadata={
                    "chunks_processed": len(text_chunks),
                    "embeddings_created": len(embeddings)
                }
            )
        except Exception as e:
            self.logger.error(f"Error processing new PDF: {str(e)}")
            raise

    async def _query_documents(self, query: str, top_k: int = 5) -> Dict[str, Any]:
        """Query existing documents in the vector database."""
        try:
            relevant_chunks = await self._retrieve_relevant_chunks(query, top_k=top_k)
            if not relevant_chunks:
                return self.create_response(
                    success=True,
                    data={"response": "No relevant documents found in the database.", "relevant_chunks": 0}
                )

            response = await self._generate_response(query, relevant_chunks)

            self.log_action("documents_queried", {
                "query": query,
                "chunks_retrieved": len(relevant_chunks)
            })

            return self.create_response(
                success=True,
                data={
                    "response": response,
                    "relevant_chunks": len(relevant_chunks),
                    "sources": list(set([chunk["metadata"]["source"] for chunk in relevant_chunks]))
                }
            )
        except Exception as e:
            self.logger.error(f"Error querying documents: {str(e)}")
            raise

    async def _extract_and_chunk_pdf(self, pdf_file) -> List[str]:
        """Extract text from PDF and split into chunks."""
        try:
            # Lazy import to avoid hard dependency failures at import time
            try:
                from pypdf import PdfReader  # type: ignore
            except Exception as e:
                self.logger.error(f"pypdf not available: {e}")
                return []

            if hasattr(pdf_file, 'read'):
                with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as temp_file:
                    content = await pdf_file.read()
                    temp_file.write(content)
                    temp_file.flush()
                    pdf_path = temp_file.name
            else:
                pdf_path = pdf_file

            reader = PdfReader(pdf_path)
            text = ""
            for page in reader.pages:
                text += page.extract_text() + "\n"

            if hasattr(pdf_file, 'read') and os.path.exists(pdf_path):
                os.unlink(pdf_path)

            chunks = self._split_text_into_chunks(text)
            return chunks
        except Exception as e:
            self.logger.error(f"Error extracting PDF text: {str(e)}")
            raise

    def _split_text_into_chunks(self, text: str) -> List[str]:
        """Split text into overlapping chunks."""
        chunks = []
        words = text.split()
        for i in range(0, len(words), self.chunk_size - self.chunk_overlap):
            chunk_words = words[i:i + self.chunk_size]
            chunk = " ".join(chunk_words)
            if chunk.strip():
                chunks.append(chunk.strip())
        return chunks

    async def _retrieve_relevant_chunks(self, query: str, top_k: int = 5, doc_filter: str = None) -> List[Dict[str, Any]]:
        """Retrieve relevant text chunks based on query similarity."""
        try:
            query_embedding = self.embedding_model.encode([query])[0]
            where_filter = {"doc_id": doc_filter} if doc_filter else None

            # Ensure list for embedding
            q_emb_list = query_embedding.tolist() if hasattr(query_embedding, 'tolist') else list(query_embedding)

            results = self.collection.query(
                query_embeddings=[q_emb_list],
                n_results=top_k,
                where=where_filter
            )

            relevant_chunks = []
            if results['documents'] and results['documents'][0]:
                for doc, metadata, distance in zip(
                    results['documents'][0],
                    results['metadatas'][0],
                    results['distances'][0]
                ):
                    relevant_chunks.append({
                        "text": doc,
                        "metadata": metadata,
                        "similarity_score": 1 - distance
                    })
            return relevant_chunks
        except Exception as e:
            self.logger.error(f"Error retrieving chunks: {str(e)}")
            return []
    async def _generate_response(self, query: str, relevant_chunks: List[Dict[str, Any]]) -> str:
        """Generate a response using an LLM if available, otherwise fall back to extractive summary."""
        llm_client = self._get_active_llm_client()

        if llm_client:
            try:
                return await self._generate_llm_summary(query, relevant_chunks, llm_client)
            except Exception as e:
                self.logger.error(f"LLM summary generation failed: {e}. Falling back to extractive summary.")

        return self._generate_extractive_summary(query, relevant_chunks)

    async def _generate_llm_summary(self, query: str, relevant_chunks: List[Dict[str, Any]], llm_client: str) -> str:
        """Generate a high-quality, abstractive summary using an LLM."""
        context = "\n\n".join([chunk['text'] for chunk in relevant_chunks])
        prompt = f"""You are a helpful assistant that synthesizes information to produce a high-quality summary.
        Based on the following context, please provide a comprehensive, well-structured summary that answers the user's query: '{query}'.

        **Context:**
        {context}

        **Instructions:**
        1.  Start with a brief introductory paragraph that directly answers the user's query.
        2.  Use thematic Markdown headings (e.g., `### Key Concepts`, `### Technical Details`) to structure the summary.
        3.  Under each heading, use bullet points to highlight the most important points.
        4.  Bold key terms and phrases within the bullet points.
        5.  Ensure the summary is abstractive, fluent, and easy to read. Do not simply copy-paste from the context.

        **Summary:**
        """

        if llm_client == "groq":
            chat_completion = await self.groq_client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model="llama3-8b-8192",
            )
            return chat_completion.choices[0].message.content
        elif llm_client == "gemini":
            response = await self.gemini_model.generate_content_async(prompt)
            return response.text

        raise ValueError(f"Unknown LLM client: {llm_client}")

    def _generate_extractive_summary(self, query: str, relevant_chunks: List[Dict[str, Any]]) -> str:
        """Generate a structured, extractive summary as a fallback."""
        if not relevant_chunks:
            return "No relevant information found in the documents."

        # (The previous logic for extractive summary is now here)
        seen = set()
        deduped: List[Dict[str, Any]] = []
        for ch in relevant_chunks:
            cleaned = " ".join(ch["text"].split())
            if cleaned not in seen:
                seen.add(cleaned)
                deduped.append({**ch, "text": cleaned})
        relevant_chunks = deduped[:5]

        import re
        q_terms = [t for t in re.split(r'\W+', query.lower()) if len(t) > 3]
        keywords = q_terms[:6] or ["method", "result", "evaluation"]

        def bold_keywords(text: str) -> str:
            for kw in keywords:
                text = re.sub(rf'\b({re.escape(kw)})\b', r'**\1**', text, flags=re.IGNORECASE)
            return text

        all_text = " ".join(ch["text"] for ch in relevant_chunks)
        sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', all_text) if len(s.split()) >= 6]
        top = sorted(sentences, key=lambda s: sum(1 for t in s.lower().split() if t in q_terms), reverse=True)[:3]

        lines: List[str] = [f"### Key takeaways for '{query}'"]
        for s in top:
            lines.append(f"- {bold_keywords(s)}")

        lines.append("\n### Evidence snippets")
        for i, ch in enumerate(relevant_chunks[:3], 1):
            src = ch.get("metadata", {}).get("source", "document")
            sim = ch.get("similarity_score", 0.0)
            snip = bold_keywords(ch["text"])[:220] + "..."
            lines.append(f"{i}. ({sim:.2f}) {snip} — _source: {src}_")

        sources = sorted({ch.get("metadata", {}).get("source", "document") for ch in relevant_chunks})
        lines.append("\n### Sources")
        for s in sources:
            lines.append(f"- {s}")

        lines.append("\n### Metadata")
        lines.append(f"- Relevant chunks considered: {len(relevant_chunks)}")

        return "\n".join(lines)
