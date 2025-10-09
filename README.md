# Multi-Agent AI System

[![FastAPI](https://img.shields.io/badge/FastAPI-0.118.0-009485.svg)](https://fastapi.tiangolo.com)
[![Python](https://img.shields.io/badge/Python-3.8%2B-blue)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

A sophisticated multi-agent AI system that dynamically routes queries to specialized agents for optimal response generation. The system includes PDF document processing, web search, academic paper retrieval, and intelligent query routing.

## 🌟 Features

- **Dynamic Query Routing**: Intelligent controller agent routes queries to appropriate specialists
- **PDF RAG Processing**: Upload and analyze PDF documents with vector embeddings
- **Web Search Integration**: Real-time web search using DuckDuckGo and SerpAPI
- **Academic Paper Search**: ArXiv integration for research paper queries
- **Comprehensive Logging**: Full traceability of all system operations
- **Modern Web UI**: Responsive interface with real-time feedback
- **High Performance**: Optimized for concurrent users and fast response times

## 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Frontend UI   │────│  FastAPI Backend │────│ Agent Ecosystem │
│                 │    │                 │    │                 │
│ • Search Box    │    │ • /ask          │    │ • Controller    │
│ • PDF Upload    │    │ • /upload_pdf   │    │ • PDF RAG       │
│ • Results View  │    │ • /logs         │    │ • Web Search    │
│ • Logs Display  │    │ • /status       │    │ • ArXiv         │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                │
                                ▼
                       ┌─────────────────┐
                       │ Vector Database │
                       │    (ChromaDB)   │
                       └─────────────────┘
```

## 🚀 Quick Start

### Prerequisites

- Python 3.8 or higher
- 8GB+ RAM recommended
- Internet connection for web search and ArXiv features

### Installation

1. **Clone the repository**:
   ```bash
   git clone <your-repo-url>
   cd multi-agent-system
   ```

2. **Create and activate virtual environment**:
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\\Scripts\\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment variables**:
   ```bash
   cp .env.example .env
   # Edit .env file with your API keys
   ```

5. **Create sample PDFs** (optional):
   ```bash
   python create_sample_pdfs.py
   ```

6. **Start the application**:
   ```bash
   cd backend
   python main.py
   ```

7. **Open your browser** to `http://localhost:8000`

## 🔧 Configuration

### Environment Variables

Create a `.env` file in the project root with the following variables:

```env
# LLM API Keys (at least one required)
GROQ_API_KEY=your_groq_api_key_here
GOOGLE_AI_API_KEY=your_google_ai_api_key_here

# Optional: Web Search API
SERPAPI_KEY=your_serpapi_key_here

# Application Settings
DEBUG=True
LOG_LEVEL=INFO

# Vector Database Settings
CHROMA_PERSIST_DIRECTORY=./chroma_db
PDF_UPLOAD_DIRECTORY=./uploads
MAX_FILE_SIZE_MB=10
```

### API Keys Setup

1. **Groq API** (Recommended):
   - Visit [Groq Console](https://console.groq.com)
   - Create an account and generate an API key
   - Add to `.env` as `GROQ_API_KEY`

2. **Google AI Studio** (Alternative):
   - Visit [Google AI Studio](https://aistudio.google.com)
   - Get API key for Gemini models
   - Add to `.env` as `GOOGLE_AI_API_KEY`

3. **SerpAPI** (Optional - for enhanced web search):
   - Visit [SerpAPI](https://serpapi.com)
   - Get API key for Google Search
   - Add to `.env` as `SERPAPI_KEY`

## 📖 Usage

### Web Interface

1. **Text Queries**: Enter any question in the search box
2. **PDF Analysis**: Upload a PDF and ask questions about it
3. **View Logs**: Click "View Recent Logs" to see system activity

### API Endpoints

#### POST /ask
Submit a text query to the system.

```json
{
  "query": "What are the latest developments in AI?"
}
```

#### POST /upload_pdf
Upload and analyze a PDF document.

```bash
curl -X POST "http://localhost:8000/upload_pdf" \
  -F "file=@document.pdf" \
  -F "query=Summarize this document"
```

#### GET /logs
Retrieve recent system logs.

```bash
curl "http://localhost:8000/logs?limit=20"
```

#### GET /status
Get system status and health information.

## 🤖 Agent Details

### Controller Agent
- **Purpose**: Routes queries to appropriate specialized agents
- **Methods**: Rule-based patterns + LLM-based routing
- **Features**: Confidence scoring, decision logging, fallback strategies

### PDF RAG Agent
- **Purpose**: Process and query PDF documents
- **Technology**: ChromaDB + sentence-transformers embeddings
- **Features**: Text chunking, semantic search, context preservation

### Web Search Agent
- **Purpose**: Real-time web information retrieval
- **Providers**: DuckDuckGo (primary), SerpAPI (fallback)
- **Features**: Result summarization, relevance scoring

### ArXiv Agent
- **Purpose**: Academic paper search and summarization
- **Data Source**: ArXiv.org API
- **Features**: Category filtering, date-based sorting, paper metadata

## 📊 Monitoring and Logging

The system provides comprehensive logging and monitoring:

- **Structured JSON Logs**: All events logged in machine-readable format
- **Request Tracing**: Full request lifecycle tracking
- **Performance Metrics**: Response times, success rates, resource usage
- **Error Tracking**: Detailed error logs with context
- **Audit Trail**: Security events and file uploads

Log files are stored in the `logs/` directory:
- `multi-agent-system.log`: Main application logs
- `errors.log`: Error-specific logs
- `audit.log`: Security and audit events

## 🧪 Testing

Run the test suite:

```bash
# Install test dependencies
pip install -r requirements.txt

# Run tests
python -m pytest tests/ -v

# Run with coverage
python -m pytest tests/ --cov=agents --cov=backend --cov-report=html
```

### Test Coverage

The test suite covers:
- Agent routing logic
- PDF processing functionality
- Web search integration
- ArXiv query handling
- API endpoint validation
- Error handling scenarios

## 🚀 Deployment

### Local Development

```bash
cd backend
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Production Deployment

#### Using Docker

```bash
# Build image
docker build -t multi-agent-system .

# Run container
docker run -p 8000:8000 --env-file .env multi-agent-system
```

#### Using Render

1. Connect your GitHub repository to Render
2. Set environment variables in Render dashboard
3. Deploy as a Web Service
4. Use the provided URL to access your application

#### Using Hugging Face Spaces

1. Create a new Space on Hugging Face
2. Upload your code to the Space repository
3. Add a `requirements.txt` file
4. Set secrets (environment variables) in Space settings

### Environment-Specific Configurations

#### Development
- Enable debug mode
- Detailed logging
- Hot reloading

#### Production
- Disable debug mode
- Optimized logging levels
- Security headers enabled
- Rate limiting configured

## 📈 Performance Optimization

### Recommended System Specifications

- **Minimum**: 4 CPU cores, 8GB RAM, 50GB storage
- **Recommended**: 8 CPU cores, 16GB RAM, 100GB SSD
- **High Load**: 16+ CPU cores, 32GB+ RAM, NVMe storage

### Scaling Strategies

1. **Horizontal Scaling**: Deploy multiple backend instances
2. **Database Optimization**: Use read replicas for ChromaDB
3. **Caching**: Implement Redis for frequent queries
4. **CDN**: Use CDN for static assets

## 🔒 Security

### Security Features

- Input validation and sanitization
- File upload restrictions (PDF only, size limits)
- API rate limiting
- Secure environment variable handling
- Comprehensive audit logging

### Security Best Practices

1. Regularly update dependencies
2. Use strong API keys and rotate them periodically
3. Monitor logs for suspicious activity
4. Implement proper access controls
5. Use HTTPS in production

## 🤝 Contributing

We welcome contributions! Please follow these steps:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Development Guidelines

- Follow PEP 8 style guidelines
- Add tests for new features
- Update documentation for API changes
- Use type hints where appropriate
- Write clear commit messages

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🆘 Support

### Common Issues

1. **"No API key provided"**: Ensure you've set up your `.env` file correctly
2. **"PDF processing failed"**: Check file format and size limits
3. **"Web search unavailable"**: Verify internet connection
4. **"Module not found"**: Ensure virtual environment is activated

### Getting Help

- Check the [Issues](../../issues) page for known problems
- Review logs in the `logs/` directory
- Use the `/status` endpoint to check system health
- Join our [Discussions](../../discussions) for community support

## 📚 Additional Resources

- [FastAPI Documentation](https://fastapi.tiangolo.com)
- [ChromaDB Documentation](https://docs.trychroma.com)
- [Groq API Documentation](https://console.groq.com/docs)
- [ArXiv API Documentation](https://arxiv.org/help/api)

## 🎯 Roadmap

### Version 2.0
- [ ] Multi-user support with authentication
- [ ] Advanced query analytics and insights
- [ ] Custom agent marketplace
- [ ] Enhanced PDF processing (OCR, tables)
- [ ] Real-time collaborative features

### Version 1.1
- [ ] Docker Compose setup
- [ ] Performance monitoring dashboard
- [ ] Advanced caching strategies
- [ ] Multi-language support
- [ ] Enhanced security features

---

**Built with ❤️ by the Multi-Agent AI Team**