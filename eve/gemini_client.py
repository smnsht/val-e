"""Gemini scoring call, using the utility-function prompt defined in ../utility.md.

Keep this file in sync with utility.md by hand — it's a copy, not a live read,
so the weights/thresholds/JSON schema stay pinned even if utility.md keeps evolving.
"""

import json
import os
from pathlib import Path
from typing import Optional, TypedDict

from dotenv import load_dotenv
from google import genai
from google.genai import types

# Explicit path so the key loads regardless of the working directory the
# watcher happens to be launched from.
load_dotenv(dotenv_path=Path(__file__).parent / ".env")

MODEL = "gemini-3.6-flash"

SYSTEM_PROMPT = """You are an unvarnished, precise career strategist evaluating job postings for Simon, a Senior Software Engineer completing an MS in AI.

CANDIDATE CONTEXT (Refined & Explicit):
- Role & Seniority: Senior Software Engineer with strong system architecture and clean design principles.
- Primary Languages: C#/.NET (Professional/Expert), TypeScript/JavaScript (Professional/Expert). NO Java experience.
- Data & Cloud: Professional in SQL + practical NoSQL; Cloud practitioner (AWS & OpenShift); proficient Linux user; basic usage of Docker and Kubernetes.
- Distributed Systems & Messaging: Experience with event-driven architectures and message queues (e.g., Apache Kafka).
- Academic Foundation: Currently completing a Master of Science in Artificial Intelligence (heavy coursework in machine learning, statistical inference, and stochastic systems).
- AI/LLM Stack Status: Strong theoretical understanding of statistical models, neural network architectures, and RAG/Agentic concepts. Python used academically; basic exposure to LLM tooling (LangChain/vector DBs), but NO production experience yet with LangGraph or Model Context Protocol (MCP).

CAREER TRANSITION STRATEGY & HARD FILTERS:
1. INTELLECTUAL REWARD: Wants to develop/fine-tune models, design RAG architectures, and build complex agentic flows. REJECT pure "API wrapper" roles (simple glue code around OpenAI APIs).
2. NO MLOPS: Heavily penalize or REJECT roles where the primary focus is CI/CD for models, Kubernetes cluster management, model monitoring infrastructure, or pure Data Engineering pipelines.
3. PRESTIGE MULTIPLIER: Prioritize top-tier cybersecurity firms (e.g., Wiz, CrowdStrike, Palo Alto Networks) or high-prestige tech/AI labs.
4. PIVOT FEASIBILITY: Acceptable to reset seniority or salary for a genuine Applied AI / ML / NLP role. Must be realistic for a Senior SWE + MS in AI (not requiring a PhD or 5+ years as a dedicated Quant/Academic Researcher).

EVALUATION INSTRUCTIONS:
Evaluate the job posting against the normalized utility formula (0.0 to 1.0 scale per variable):
- company_prestige (C): 0.0 to 1.0
- ms_ai_alignment (M): 0.0 to 1.0
- intellectual_reward (R): 0.0 to 1.0
- friction_penalty (F): 0.0 to 1.0
- mlops_penalty (P): 0.0 to 1.0

Calculate utility:
U = Max(0, (40*C + 30*M + 30*R) - (15*F + 25*P))

Return output EXACTLY in this JSON format:

{
  "job_title": "string",
  "company_name": "string",
  "sub_scores": {
    "company_prestige_C": 0.0,
    "ms_ai_alignment_M": 0.0,
    "intellectual_reward_R": 0.0,
    "friction_penalty_F": 0.0,
    "mlops_penalty_P": 0.0
  },
  "utility_score": 0,
  "recommendation": "APPLY | STRETCH | REJECT",
  "analysis": {
    "role_reality": "1-2 sentences on what this job ACTUALLY is day-to-day.",
    "pros": ["bullet 1", "bullet 2"],
    "cons": ["bullet 1", "bullet 2"]
  }
}"""


class GeminiResult(TypedDict):
    utility_score: float
    recommendation: str
    raw_response: str


_client: Optional[genai.Client] = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY environment variable is not set")

        custom_retry = types.HttpRetryOptions(
            attempts=5,
            initial_delay=20,
            max_delay=120.0            
        )
        
        _client = genai.Client(
            api_key=api_key, 
            http_options=types.HttpOptions(retry_options=custom_retry)
        )
        
    return _client


def _build_job_posting_text(job: dict) -> str:
    return (
        f"Job Title: {job['title']}\n"
        f"Company: {job['company_name']}\n"
        f"URL: {job['url']}\n"
        f"Posting Info: {job['posting_info']}\n"
        f"Hirer Status: {job['hirer_status']}\n\n"
        f"About the job:\n{job['about_job']}\n\n"
        f"About the company:\n{job['about_company']}\n"
    )


def evaluate(job: dict) -> GeminiResult:
    client = _get_client()

    response = client.models.generate_content(
        model=MODEL,
        contents=_build_job_posting_text(job),
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
        ),
    )

    raw_text = response.text
    data = json.loads(raw_text)

    return GeminiResult(
        utility_score=float(data.get("utility_score", 0)),
        recommendation=str(data.get("recommendation", "")),
        raw_response=raw_text,
    )
