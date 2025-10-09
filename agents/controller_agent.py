import os
import re
import json
from typing import Dict, List, Any, Optional
from .base_agent import BaseAgent


class ControllerAgent(BaseAgent):
    """Controller agent that routes queries to appropriate specialized agents."""

    def __init__(self):
        super().__init__("Controller")
        self.groq_client = None
        self.gemini_model = None

        # Initialize LLM clients
        self._init_llm_clients()

        # Define routing rules (pattern-based)
        self.routing_rules = {
            "pdf_rag": [
                r"summarize.*pdf|pdf.*summary",
                r"extract.*from.*pdf|pdf.*extract",
                r"analyze.*document|document.*analysis",
                r"what.*does.*this.*pdf|pdf.*content"
            ],
            "arxiv": [
                r"recent.*papers?|papers?.*recent",
                r"arxiv|ar[xX]iv",
                r"research.*papers?|papers?.*research",
                r"latest.*publications?|publications?.*latest"
            ],
            "web_search": [
                r"latest.*news|news.*latest",
                r"current.*events|events.*current",
                r"recent.*developments?|developments?.*recent",
                r"what.*happening|happening.*now",
                r"search.*web|web.*search"
            ]
        }

    # ---------------------------------------------------------------------
    # Initialization
    # ---------------------------------------------------------------------
    def _init_llm_clients(self):
        """Initialize LLM clients based on available API keys."""
        groq_key = os.getenv("GROQ_API_KEY")
        google_key = os.getenv("GOOGLE_AI_API_KEY")

        # Initialize Groq client if package and key are available
        if groq_key:
            try:
                from groq import Groq  # type: ignore
                self.groq_client = Groq(api_key=groq_key)
                self.logger.info("Groq client initialized")
            except Exception as e:
                self.logger.warning(f"Groq client unavailable: {e}")
                self.groq_client = None

        # Initialize Google Gemini if package and key are available
        if google_key:
            try:
                import google.generativeai as genai  # type: ignore
                genai.configure(api_key=google_key)
                self.gemini_model = genai.GenerativeModel('gemini-1.0-pro')
                self.logger.info("Gemini client initialized")
            except Exception as e:
                self.logger.warning(f"Gemini client unavailable: {e}")
                self.gemini_model = None

    # ---------------------------------------------------------------------
    # Main entry point
    # ---------------------------------------------------------------------
    async def process_query(self, query: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Route query to appropriate agents based on content analysis."""
        try:
            routing_decision = await self._analyze_and_route(query, context)

            self.log_action("routing_decision", {
                "query": query,
                "decision": routing_decision,
                "reasoning": routing_decision.get("reasoning", "")
            })

            return self.create_response(
                success=True,
                data=routing_decision,
                metadata={"query_length": len(query)}
            )

        except Exception as e:
            self.logger.error(f"Error in query routing: {str(e)}")
            return self.create_response(
                success=False,
                error=f"Routing error: {str(e)}"
            )

    # ---------------------------------------------------------------------
    # Core routing logic
    # ---------------------------------------------------------------------
    async def _analyze_and_route(self, query: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Analyze query and determine routing using context, rules, and LLM."""

        # ✅ 1. Manual override (context.agent)
        if context and "agent" in context:
            agent_name = context["agent"].lower()
            self.logger.info(f"Routing forced by context to: {agent_name}")
            return {
                "agents": [agent_name],
                "reasoning": f"Manual override in context: agent='{agent_name}'",
                "confidence": 1.0,
                "method": "manual_override"
            }

        # ✅ 2. Context-based PDF upload logic
        has_pdf_upload = context and context.get("has_pdf_upload", False)
        if has_pdf_upload and "summarize" in query.lower():
            return {
                "agents": ["pdf_rag"],
                "reasoning": "PDF uploaded and query asks for summarization - routing to PDF RAG agent",
                "confidence": 0.95,
                "method": "context_aware"
            }

        # ✅ 3. Rule-based routing
        rule_based_agents = self._rule_based_routing(query)
        if rule_based_agents:
            return {
                "agents": rule_based_agents,
                "reasoning": f"Rule-based match for agents: {', '.join(rule_based_agents)}",
                "confidence": 0.8,
                "method": "rule_based"
            }

        # ✅ 4. LLM-based fallback
        llm_routing = await self._llm_based_routing(query)
        if llm_routing:
            return llm_routing

        # ✅ 5. Default fallback
        return {
            "agents": ["web_search"],
            "reasoning": "No specific pattern matched - defaulting to web search",
            "confidence": 0.3,
            "method": "default"
        }

    # ---------------------------------------------------------------------
    # Helper methods
    # ---------------------------------------------------------------------
    def _rule_based_routing(self, query: str) -> List[str]:
        """Apply regex routing rules."""
        query_lower = query.lower()
        matched_agents = []

        for agent_name, patterns in self.routing_rules.items():
            for pattern in patterns:
                if re.search(pattern, query_lower):
                    matched_agents.append(agent_name)
                    break  # Stop after first match per agent

        return matched_agents

    async def _llm_based_routing(self, query: str) -> Optional[Dict[str, Any]]:
        """Use LLM (Groq/Gemini) for routing if rules fail."""
        routing_prompt = f"""
        You are a query router for a multi-agent AI system.

        Agents:
        - pdf_rag → For PDF/document content and summarization
        - arxiv → For academic research and scientific papers
        - web_search → For general web, news, and real-time queries

        Query: "{query}"

        Return valid JSON:
        {{
          "agents": ["pdf_rag"],
          "reasoning": "Query references a PDF document",
          "confidence": 0.9
        }}
        """

        try:
            if self.groq_client:
                response = self.groq_client.chat.completions.create(
                    messages=[{"role": "user", "content": routing_prompt}],
                    model="mixtral-8x7b-32768",
                    temperature=0.1
                )
                result_text = response.choices[0].message.content
            elif self.gemini_model:
                response = self.gemini_model.generate_content(routing_prompt)
                result_text = response.text
            else:
                return None

            # Extract JSON from model response
            json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
            if json_match:
                routing_result = json.loads(json_match.group())
                routing_result["method"] = "llm_based"
                return routing_result

        except Exception as e:
            self.logger.error(f"LLM routing failed: {str(e)}")

        return None

    def get_routing_explanation(self, query: str, routing_decision: Dict[str, Any]) -> str:
        """Generate human-readable explanation of routing decision."""
        agents = routing_decision.get("agents", [])
        reasoning = routing_decision.get("reasoning", "")
        method = routing_decision.get("method", "unknown")

        return f"Query routed to {', '.join(agents)} agent(s) using {method} method. Reasoning: {reasoning}"
