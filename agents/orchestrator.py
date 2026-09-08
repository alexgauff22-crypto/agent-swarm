import asyncio
import logging
from agents.router import route_lead
from agents.research import research_lead
from agents.estimator import estimate_lead
from agents.proposal import write_proposal

logger = logging.getLogger(__name__)

async def process_lead(lead_text: str) -> dict:
    logger.info("Processing lead", extra={"length": len(lead_text)})
    
    route = await route_lead(lead_text)
    if not route.get("proceed", True):
        return {"error": "Задача не подходит для обработки", "route": route}
    
    complexity = route.get("complexity", "medium")
    language = route.get("language", "ru")
    
    research, estimate = await asyncio.gather(
        research_lead(lead_text),
        estimate_lead(lead_text, complexity)
    )
    
    proposal = await write_proposal(lead_text, research, estimate, language)
    
    return {
        "proposal": proposal,
        "estimate": estimate,
        "research": research,
        "route": route
    }
