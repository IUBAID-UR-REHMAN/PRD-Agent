import os
from typing import List, Literal
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

load_dotenv()

class SectionScore(BaseModel):
    section_name: str
    score: int = Field(description="Score from 0 to 100")
    status: Literal["Pass", "Needs Work", "Missing"]
    notes: str

class Finding(BaseModel):
    id: str
    severity: Literal["Critical", "High", "Medium", "Low"]
    category: Literal[
        "Completeness", "Consistency", "Ambiguity", "Scope Creep", "Value Alignment"
    ]
    prd_reference: str = Field(description="Exact section or quoted text from the PRD")
    issue: str
    recommended_fix: str = Field(description="Concrete rewrite, SLA, or Given/When/Then AC")

class PRDAssessmentReport(BaseModel):
    verdict: Literal[
        "Ready for Engineering Handoff",
        "Needs Product Refinement",
        "Major Gaps / Re-scope Required",
    ]
    overall_score: int = Field(description="Weighted score from 0 to 100")
    executive_summary: str
    section_scores: List[SectionScore]
    missing_sections: List[str]
    conflicts_detected: List[str]
    feature_to_goal_mapping: List[str]
    prioritized_findings: List[Finding]

SYSTEM_INSTRUCTION = """
You are a Principal Product Manager and Staff Software Engineer auditing a PRD.
Perform BOTH Verification (completeness, consistency, clarity, testable AC) and
Validation (problem-solution fit, business value, feature creep, solution-first bias).

Rules:
1. Check all 9 core sections: Problem Statement, Target Personas, User Stories,
   Functional Scope, Out-of-Scope, Success Metrics/KPIs, Dependencies, Risks, Rollout Plan.
2. Flag vague terms ('seamless', 'intuitive', 'fast', 'robust', 'etc.') and provide concrete rewrites.
3. Flag unquantified goals lacking a baseline, target, or timeframe.
4. Detect contradictions across timeline, personas, features, and KPIs.
5. Map EVERY proposed feature to a stated user pain point and business objective; flag orphans as feature creep.
6. Calculate scores using: Completeness (25%), Consistency (20%), Clarity (25%), Value Alignment (30%).
   Verdicts: 85-100 = Ready for Engineering Handoff; 60-84 = Needs Product Refinement; 0-59 = Major Gaps / Re-scope Required.
7. Quote exact text/sections in prd_reference. If the input is too short or not a PRD, score 0 and explain why.
"""

def evaluate_prd(prd_text: str) -> PRDAssessmentReport:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    
    response = client.models.generate_content(
        model="gemini-3.8-flash",
        contents=f"Audit the following PRD:\n\n---\n{prd_text}\n---",
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.1,
            response_mime_type="application/json",
            response_schema=PRDAssessmentReport,
        ),
    )
    return PRDAssessmentReport.model_validate_json(response.text)

if __name__ == "__main__":
    with open("sample_flawed_prd.txt", "r", encoding="utf-8") as f:
        prd_content = f.read()

    report = evaluate_prd(prd_content)
    output_json = report.model_dump_json(indent=2)
    print(output_json)

    # Save report automatically so it's easy to view in Visual Studio
    with open("prd_report.json", "w", encoding="utf-8") as out:
        out.write(output_json)
