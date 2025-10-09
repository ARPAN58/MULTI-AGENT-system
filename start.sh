#!/bin/bash

# Multi-Agent AI System Startup Script

echo "🚀 Starting Multi-Agent AI System..."

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "🔄 Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "📥 Installing dependencies..."
pip install -r requirements.txt

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo "⚠️  No .env file found. Copying example..."
    cp .env.example .env
    echo "⚠️  Please edit .env file with your API keys before continuing."
    echo "   Required: Either GROQ_API_KEY or GOOGLE_AI_API_KEY"
    read -p "Press Enter once you've configured your API keys..."
fi

# Create necessary directories
echo "📁 Creating directories..."
mkdir -p logs uploads chroma_db

# Start the application
echo "🌟 Starting the Multi-Agent AI System..."
echo "🌐 Open your browser to: http://localhost:8000"
echo "⚡ Press Ctrl+C to stop the server"
echo ""

cd backend
python main.py