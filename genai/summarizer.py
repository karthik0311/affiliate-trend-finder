from __future__ import annotations

import logging
import json
from typing import Any, Dict, List, Optional, Callable

from pydantic import BaseModel, Field
from openai import OpenAI

logger = logging.getLogger(__name__)

# Single shared OpenAI client (reads OPENAI_API_KEY from env)
client = OpenAI()


# -------------------------------------------------------------------
# Optional: keep get_llm name (now just returns the OpenAI client)
# -------------------------------------------------------------------
def get_llm(
    model: str = "gpt-4o-mini",
    temperature: float = 0.3,
    streaming: bool = False,
    callbacks: Optional[List[Any]] = None,
) -> OpenAI:
    """
    Kept for backward-compatibility with previous LangChain-style code.
    Returns a shared OpenAI client. `model`, `temperature`, `streaming`,
    and `callbacks` are applied per-call, not on this client.
    """
    return client


# -------------------------------------------------------------------
# Pydantic models (unchanged)
# -------------------------------------------------------------------
class SEOCategorySummary(BaseModel):
    """SEO-friendly summary for a category page."""
    meta_title: str = Field(..., description="Short SEO title (<= 60 chars)")
    meta_description: str = Field(..., description="Meta description (<= 160 chars)")
    h1_heading: str = Field(..., description="Primary heading for the page")
    intro_paragraph: str = Field(..., description="Intro paragraph for human readers")
    keywords: List[str] = Field(
        ..., description="List of keyphrases to target (3–8 items)"
    )


class ProductFeatureSummary(BaseModel):
    """Summary of a single product's features + benefits."""
    short_title: str
    key_features: List[str]
    ideal_for: str
    main_benefit: str
    call_to_action: str


class ReviewSummary(BaseModel):
    """Aggregated review summary: pros/cons/sentiment."""
    overall_sentiment: str
    pros: List[str]
    cons: List[str]
    one_line_verdict: str


# -------------------------------------------------------------------
# Simple retry wrapper
# -------------------------------------------------------------------
def with_retry(func: Callable[..., Any], max_retries: int = 3) -> Any:
    """
    Very lightweight retry logic around LLM calls.
    Retries function up to `max_retries` times on exceptions.
    """
    last_exc: Optional[Exception] = None
    for attempt in range(1, max_retries + 1):
        try:
            return func()
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            logger.warning("LLM call failed (attempt %s/%s): %s", attempt, max_retries, exc)
    if last_exc:
        raise last_exc


# -------------------------------------------------------------------
# Low-level helpers: call OpenAI and parse
# -------------------------------------------------------------------
def _call_openai_json(
    model: str,
    system_prompt: str,
    user_prompt: str,
    response_model: type[BaseModel],
    temperature: float = 0.3,
) -> BaseModel:
    """
    Helper to call OpenAI Chat Completions API and parse JSON into a Pydantic model.
    """
    response = client.chat.completions.create(
        model=model,
        temperature=temperature,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    content = response.choices[0].message.content or "{}"
    data = json.loads(content)
    return response_model.model_validate(data)


def _call_openai_text(
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.3,
) -> str:
    """
    Helper to call OpenAI Chat Completions API and return plain text.
    """
    response = client.chat.completions.create(
        model=model,
        temperature=temperature,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    return response.choices[0].message.content or ""


# -------------------------------------------------------------------
# 1) SEO-style Category Summary  (same function name)
# -------------------------------------------------------------------
def summarize_category_seo(
    category_name: str,
    products: List[Dict[str, Any]],
    *,
    model: str = "gpt-4o-mini",
    streaming: bool = False,
    callbacks: Optional[List[Any]] = None,
) -> SEOCategorySummary:
    """
    Build an SEO-optimized summary for a category page
    from a list of products (title, price, rating, etc.).
    """

    items_text = "\n".join(
        [
            f"{i+1}. {p.get('title', '')} | Price: {p.get('price')} | "
            f"Rating: {p.get('rating')}"
            for i, p in enumerate(products)
        ]
    )

    system_prompt = "You are an expert SEO writer for an affiliate website."

    user_prompt = f"""
Category: {category_name}

Below is a list of top products in this category:
{items_text}

Write a concise SEO-focused summary for this category.

Return a JSON object with the following keys:
- meta_title: string, <= 60 chars
- meta_description: string, <= 160 chars
- h1_heading: string
- intro_paragraph: string
- keywords: list of 3–8 short keyphrases
"""

    def _run() -> SEOCategorySummary:
        return _call_openai_json(
            model=model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_model=SEOCategorySummary,
            temperature=0.3,
        )

    result: SEOCategorySummary = with_retry(_run)
    return result


def seo_category_summary_tool(category_name: str, products: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Wrapper around summarize_category_seo.
    Kept as a plain function (no LangChain tool decorator).
    """
    summary = summarize_category_seo(category_name, products)
    return summary.model_dump()


# -------------------------------------------------------------------
# 2) Product Feature Summary (same function name)
# -------------------------------------------------------------------
def summarize_product_features(
    product: Dict[str, Any],
    *,
    model: str = "gpt-4o-mini",
    streaming: bool = False,
    callbacks: Optional[List[Any]] = None,
) -> ProductFeatureSummary:
    """
    Summarize features & benefits of a single product into a
    conversion-focused block for your UI or product page.
    """

    system_prompt = "You are a product copywriter for an affiliate marketing site."

    extra = {
        k: v
        for k, v in product.items()
        if k not in ("title", "price", "rating")
    }

    user_prompt = f"""
Write a conversion-focused summary for this product.
Use simple, benefit-driven language.

Product data:
Title: {product.get("title")}
Price: {product.get("price")}
Rating: {product.get("rating")}
Extra: {json.dumps(extra, ensure_ascii=False)}

Return a JSON object with the following keys:
- short_title: short human-friendly title
- key_features: list of 3–7 bullet-style feature strings
- ideal_for: one sentence about who this product is best for
- main_benefit: one sentence summarizing the main benefit
- call_to_action: short, persuasive CTA
"""

    def _run() -> ProductFeatureSummary:
        return _call_openai_json(
            model=model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_model=ProductFeatureSummary,
            temperature=0.4,
        )

    result: ProductFeatureSummary = with_retry(_run)
    return result


def product_feature_summary_tool(product: Dict[str, Any]) -> Dict[str, Any]:
    """
    Wrapper for summarizing a single product's features.
    Returns a dict with title, key_features, ideal_for, benefit & CTA.
    """
    summary = summarize_product_features(product)
    return summary.model_dump()


# -------------------------------------------------------------------
# 3) Review Summary – simple map-reduce (same function name)
# -------------------------------------------------------------------
def _split_text(text: str, chunk_size: int = 2000, overlap: int = 200) -> List[str]:
    """
    Simple character-based text splitter with overlap.
    """
    if chunk_size <= overlap:
        raise ValueError("chunk_size must be greater than overlap")

    chunks: List[str] = []
    start = 0
    text_len = len(text)

    while start < text_len:
        end = min(start + chunk_size, text_len)
        chunks.append(text[start:end])
        if end == text_len:
            break
        start = end - overlap

    return chunks


def summarize_reviews(
    reviews: List[str],
    *,
    model: str = "gpt-4o-mini",
) -> ReviewSummary:
    """
    Summarize a list of raw review texts into pros, cons, and overall sentiment
    using a simple map-reduce style summarization implemented on top of OpenAI.
    """

    joined = "\n\n".join(reviews)

    # split long text into overlapping chunks
    chunks = _split_text(joined, chunk_size=2000, overlap=200)

    def summarize_chunk(chunk: str) -> str:
        system_prompt = "You are summarizing customer reviews for a product."
        user_prompt = f"""
Summarize the following customer reviews into a short paragraph
capturing the main points, sentiment, and recurring themes.

Reviews:
{chunk}
"""
        return _call_openai_text(
            model=model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0.2,
        )

    def _run() -> ReviewSummary:
        # map: summarize each chunk
        partial_summaries = [summarize_chunk(c) for c in chunks]
        combined_summary = "\n\n".join(partial_summaries)

        # reduce: turn combined summary into structured pros/cons/sentiment
        system_prompt = "You are analyzing product reviews."
        user_prompt = f"""
Given the following combined summary of customer feedback, extract:

- overall_sentiment (one of: very positive, positive, mixed, negative, very negative)
- pros: top 3–6 pros as short bullet-style phrases
- cons: top 3–6 cons as short bullet-style phrases
- one_line_verdict: one sentence verdict helpful to shoppers.

Return a JSON object with keys:
- overall_sentiment: string
- pros: list of strings
- cons: list of strings
- one_line_verdict: string

Combined summary:
{combined_summary}
"""

        return _call_openai_json(
            model=model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            response_model=ReviewSummary,
            temperature=0.2,
        )

    result: ReviewSummary = with_retry(_run)
    return result


def review_summary_tool(reviews: List[str]) -> Dict[str, Any]:
    """
    Wrapper around the review summarizer.
    """
    summary = summarize_reviews(reviews)
    return summary.model_dump()


# -------------------------------------------------------------------
# 4) SEO refinement "chain" replacement (same function name)
# -------------------------------------------------------------------
class SEORefinementChain:
    """
    Lightweight replacement for the previous LangChain LLMChain + ConversationBufferMemory.

    Usage:
        chain = SEORefinementChain(model="gpt-4o-mini")
        new_intro = chain.run(current_intro="...", user_feedback="...")
    """

    def __init__(self, model: str = "gpt-4o-mini") -> None:
        self.model = model
        self.chat_history: List[Dict[str, str]] = []

    def run(self, current_intro: str, user_feedback: str) -> str:
        """
        Refine the SEO intro paragraph based on user feedback while keeping
        track of chat history in this object.
        """
        system_prompt = (
            "You are refining an SEO intro paragraph for a category page. "
            "Keep the text concise, engaging, and SEO-friendly."
        )

        history_text = ""
        for msg in self.chat_history:
            role = msg["role"]
            content = msg["content"]
            history_text += f"{role.upper()}: {content}\n"

        user_prompt = f"""
Previous conversation:
{history_text}

Current SEO intro:
{current_intro}

User feedback or requested changes:
{user_feedback}

Rewrite the intro to incorporate the feedback
while keeping it SEO-friendly and concise.
"""

        response_text = _call_openai_text(
            model=self.model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0.4,
        )

        # update in-memory chat history
        self.chat_history.append({"role": "user", "content": user_feedback})
        self.chat_history.append({"role": "assistant", "content": response_text})

        return response_text

    def invoke(self, inputs: Dict[str, str]) -> str:
        """
        Convenience method to mimic LangChain-style:
            chain.invoke({"current_intro": ..., "user_feedback": ...})
        """
        return self.run(
            current_intro=inputs.get("current_intro", ""),
            user_feedback=inputs.get("user_feedback", ""),
        )


def make_seo_refinement_chain(
    *,
    model: str = "gpt-4o-mini",
) -> SEORefinementChain:
    """
    Create a refinement helper that behaves similarly to the previous
    LangChain LLMChain with ConversationBufferMemory, but using pure OpenAI.
    """
    return SEORefinementChain(model=model)


# -------------------------------------------------------------------
# Small sanity test (optional)
# -------------------------------------------------------------------
if __name__ == "__main__":
    sample_products = [
        {"title": "Boat Airdopes 131 Bluetooth Headset", "price": "₹899", "rating": "4.2"},
        {"title": "OnePlus Bullets Wireless Z2", "price": "₹1,999", "rating": "4.4"},
    ]

    # Uncomment to test (will call OpenAI API if key is set)
    # seo = summarize_category_seo("Wireless Earbuds", sample_products)
    # print("SEO summary:", seo.model_dump())

    # pf = summarize_product_features(sample_products[0])
    # print("Product summary:", pf.model_dump())

    # rv = summarize_reviews(
    #     [
    #         "Sound quality is great for the price, battery lasts long.",
    #         "Bass is decent but the mic quality is average.",
    #     ]
    # )
    # print("Review summary:", rv.model_dump())
