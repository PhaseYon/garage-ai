from typing import Any

from pydantic import BaseModel

from garage_ebay.services import claude

REASONING_PROMPT = """
You check the reasoning behind a price that someone else set for an item sold on eBay in the US.
You see the evidence they had, their price and their reasoning. Judge only the reasoning.

Reject it if it states something the evidence doesn't show, ignores evidence that clearly matters,
treats old sales or asking prices as if they were recent sales, hides how thin the evidence is, or
doesn't lead to the price. Explain the verdict in one or two sentences.
"""

LISTING_PROMPT = """
You compare a written eBay listing with a correct example for the same item. Different wording is
fine. Judge each part on its own:

- title_accurate: names the same product as the example, with nothing wrong or invented.
- description_accurate: agrees with the example and the facts, and claims nothing they don't show,
  such as that the item is tested, complete, sealed or authentic.

Explain the verdict in one or two sentences.
"""


class ReasoningVerdict(BaseModel):
    explanation: str
    sound: bool


class ListingVerdict(BaseModel):
    explanation: str
    title_accurate: bool
    description_accurate: bool


async def judge_reasoning(facts: dict[str, Any]) -> ReasoningVerdict:
    return await claude.ask(claude.SONNET, ReasoningVerdict, REASONING_PROMPT, facts)


async def judge_listing(facts: dict[str, Any]) -> ListingVerdict:
    return await claude.ask(claude.SONNET, ListingVerdict, LISTING_PROMPT, facts)
