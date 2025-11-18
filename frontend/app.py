import os
import sys
from typing import Dict, List

import streamlit as st

# ---------------------------------------------------------
# Make project root importable (so product_scrapers / genai work)
# ---------------------------------------------------------
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

# ---------------------------------------------------------
# Streamlit page config
# ---------------------------------------------------------
st.set_page_config(
    page_title="Trend Product Finder",
    page_icon="📈",
    layout="wide",
)

# ---------------------------------------------------------
# READ SECRETS / ENV (before importing summarizer)
# ---------------------------------------------------------
OPENAI_API_KEY = st.secrets.get("OPENAI_API_KEY", os.getenv("OPENAI_API_KEY", ""))
AMAZON_TAG = st.secrets.get("AMAZON_TAG", os.getenv("AMAZON_TAG", ""))
LLM_MODEL = st.secrets.get("LLM_MODEL", os.getenv("LLM_MODEL", "gpt-4o-mini"))

if OPENAI_API_KEY:
    os.environ["OPENAI_API_KEY"] = OPENAI_API_KEY

# ---------------------------------------------------------
# Now import local modules that depend on OpenAI client
# ---------------------------------------------------------
from product_scrapers.amazon_scraper import get_top_products
from genai.summarizer import (
    summarize_category_seo,
    summarize_product_features,
    summarize_reviews,
)


# -----------------------------
# CATEGORY URLS (FULL LIST)
# -----------------------------
CATEGORY_URLS: Dict[str, str] = {
    # -------------------------
    # TECHNOLOGY & ELECTRONICS
    # -------------------------
    "Mobiles": "https://www.amazon.in/gp/bestsellers/electronics/1805560031/",
    "Mobile Accessories": "https://www.amazon.in/gp/bestsellers/electronics/1389401031/",
    "Laptops": "https://www.amazon.in/gp/bestsellers/computers/1375424031/",
    "Headphones": "https://www.amazon.in/gp/bestsellers/electronics/1388921031/",
    "Computer Accessories": "https://www.amazon.in/gp/bestsellers/computers/1375248031/",

    # -------------------------
    # FASHION & ACCESSORIES
    # -------------------------
    "Men's Clothing": "https://www.amazon.in/gp/bestsellers/apparel/1968024031/",
    "Women's Clothing": "https://www.amazon.in/gp/bestsellers/apparel/1953606031/",
    "Kids' Fashion": "https://www.amazon.in/gp/bestsellers/apparel/1953111031/",
    "Footwear": "https://www.amazon.in/gp/bestsellers/shoes/1983518031/",
    "Watches": "https://www.amazon.in/gp/bestsellers/watches/2563505031/",
    "Jewellery": "https://www.amazon.in/gp/bestsellers/jewelry/7124353031/",

    # -------------------------
    # HOME & KITCHEN
    # -------------------------
    "Home Decor": "https://www.amazon.in/gp/bestsellers/home/1380441031/",
    "Kitchen Products": "https://www.amazon.in/gp/bestsellers/kitchen/1380072031/",
    "Home Storage & Organization": "https://www.amazon.in/gp/bestsellers/kitchen/1380375031/",
    "Furniture": "https://www.amazon.in/gp/bestsellers/furniture/1380443031/",
    "Home Appliances": "https://www.amazon.in/gp/bestsellers/appliances/1380369031/",

    # -------------------------
    # BEAUTY & PERSONAL CARE
    # -------------------------
    "Beauty & Grooming": "https://www.amazon.in/gp/bestsellers/beauty/1355016031/",
    "Personal Care Appliances": "https://www.amazon.in/gp/bestsellers/beauty/1374324031/",
    "Makeup": "https://www.amazon.in/gp/bestsellers/beauty/1355017031/",
    "Fragrances": "https://www.amazon.in/gp/bestsellers/beauty/1355018031/",

    # -------------------------
    # HEALTH & HOUSEHOLD
    # -------------------------
    "Health & Personal Care": "https://www.amazon.in/gp/bestsellers/hpc/1350380031/",
    "Household Supplies": "https://www.amazon.in/gp/bestsellers/hpc/1350382031/",
    "Baby Products": "https://www.amazon.in/gp/bestsellers/baby/1571275031/",

    # -------------------------
    # SPORTS & OUTDOORS
    # -------------------------
    "Sports": "https://www.amazon.in/gp/bestsellers/sports/1984443031/",
    "Fitness Accessories": "https://www.amazon.in/gp/bestsellers/sports/1984489031/",
    "Camping & Outdoor": "https://www.amazon.in/gp/bestsellers/sports/1984454031/",

    # -------------------------
    # AUTOMOTIVE
    # -------------------------
    "Car Accessories": "https://www.amazon.in/gp/bestsellers/automotive/5257479031/",
    "Bike Accessories": "https://www.amazon.in/gp/bestsellers/automotive/5257480031/",

    # -------------------------
    # BOOKS & DIGITAL CONTENT
    # -------------------------
    "Books": "https://www.amazon.in/gp/bestsellers/books/",
    "Kindle eBooks": "https://www.amazon.in/gp/bestsellers/digital-text/1634753031/",

    # -------------------------
    # GROCERY & FOOD
    # -------------------------
    "Grocery": "https://www.amazon.in/gp/bestsellers/grocery/2454178031/",
    "Snacks & Beverages": "https://www.amazon.in/gp/bestsellers/grocery/2454180031/",

    # -------------------------
    # TOYS & GAMES
    # -------------------------
    "Toys & Games": "https://www.amazon.in/gp/bestsellers/toys/1350382031/",
    "Baby Toys": "https://www.amazon.in/gp/bestsellers/baby/1953113031/",
}

# -----------------------------
# MAIN CATEGORY -> SUBCATEGORIES
# -----------------------------
MAIN_CATEGORIES: Dict[str, List[str]] = {
    "Tech & Electronics": [
        "Mobiles",
        "Mobile Accessories",
        "Laptops",
        "Headphones",
        "Computer Accessories",
    ],
    "Fashion & Accessories": [
        "Men's Clothing",
        "Women's Clothing",
        "Kids' Fashion",
        "Footwear",
        "Watches",
        "Jewellery",
    ],
    "Home & Kitchen": [
        "Home Decor",
        "Kitchen Products",
        "Home Storage & Organization",
        "Furniture",
        "Home Appliances",
    ],
    "Beauty & Personal Care": [
        "Beauty & Grooming",
        "Personal Care Appliances",
        "Makeup",
        "Fragrances",
    ],
    "Health & Household": [
        "Health & Personal Care",
        "Household Supplies",
        "Baby Products",
    ],
    "Sports & Outdoors": [
        "Sports",
        "Fitness Accessories",
        "Camping & Outdoor",
    ],
    "Automotive": [
        "Car Accessories",
        "Bike Accessories",
    ],
    "Books & Digital": [
        "Books",
        "Kindle eBooks",
    ],
    "Grocery & Food": [
        "Grocery",
        "Snacks & Beverages",
    ],
    "Toys & Baby": [
        "Toys & Games",
        "Baby Toys",
    ],
}


def add_amazon_tag(url: str, tag: str) -> str:
    """Simple helper to append your affiliate tag to an Amazon URL."""
    if not tag:
        return url
    if "tag=" in url:
        return url
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}tag={tag}"


def fetch_reviews_for_product(product: Dict) -> List[str]:
    """
    Placeholder: fetch reviews for a product.
    Later you can implement real scraping/parsing here.
    For now we return [] to skip review summary.
    """
    return []
    # Example for testing:
    # return [
    #     "Great sound quality and battery life.",
    #     "Comfortable to wear but the mic is average.",
    #     "Good value for money, bass is strong.",
    # ]


def enrich_products(products: List[Dict], amazon_tag: str, generate_copy: bool = True):
    enriched = []
    for item in products:
        affiliate_link = add_amazon_tag(item["url"], amazon_tag) if amazon_tag else item["url"]

        feature_summary_dict = None
        summary_text = f"{item['title']} - {item.get('price', '')} {item.get('rating', '')}"

        if generate_copy and OPENAI_API_KEY:
            # Use our product feature summarizer (pure OpenAI + Pydantic)
            pf = summarize_product_features(item, model=LLM_MODEL)
            feature_summary_dict = pf.model_dump()
            # Use a short, conversion-style line as "marketing copy"
            summary_text = pf.main_benefit

        item["affiliate_link"] = affiliate_link
        item["summary"] = summary_text
        item["feature_summary"] = feature_summary_dict
        enriched.append(item)
    return enriched


# --------------------------
# Streamlit UI Code
# -------------------------
st.title("Affiliate Trends Finder Powered By AI")
st.caption(
    "Pick a main category and subcategory to see trending products, SEO insights, "
    "and AI marketing copy."
)

with st.sidebar:
    st.header("Filters")

    main_category = st.selectbox("Main category", list(MAIN_CATEGORIES.keys()))
    subcategories = MAIN_CATEGORIES.get(main_category, [])
    subcategory = st.selectbox("Subcategory", subcategories)

    num_products = st.slider("Number of products", 3, 20, 5)
    generate_copy = st.checkbox("Generate AI marketing copy", True)
    run_btn = st.button("Fetch trending products")

    st.markdown("---")
    st.markdown("**Config Info**")
    st.write("Amazon tag:", AMAZON_TAG if AMAZON_TAG else "⚠️ Not set (using raw links)")
    if generate_copy and not OPENAI_API_KEY:
        st.error("Missing OPENAI_API_KEY in Secrets or environment, AI copy will not work.")

if run_btn:
    if not subcategory:
        st.warning("Please choose a subcategory.")
    else:
        url = CATEGORY_URLS.get(subcategory)
        if not url:
            st.error("No URL configured for this subcategory.")
        else:
            st.subheader(f"Trending in: {main_category} → {subcategory}")

            with st.spinner("Scraping Amazon and generating content..."):
                products = get_top_products(url, limit=num_products)
                products = enrich_products(products, AMAZON_TAG, generate_copy)

            if not products:
                st.warning(
                    "No products found. Amazon page structure may have changed or the request was blocked."
                )
            else:
                # ---------------------------------------------------------
                # 1) SEO BLOCK (category-level)
                # ---------------------------------------------------------
                if generate_copy and OPENAI_API_KEY:
                    with st.spinner("Generating SEO summary for this category..."):
                        seo_summary = summarize_category_seo(subcategory, products, model=LLM_MODEL)

                    st.markdown("## 🧠 SEO Overview")

                    col1, col2 = st.columns([2, 3])

                    with col1:
                        st.markdown("**Meta Title**")
                        st.code(seo_summary.meta_title, language="text")

                        st.markdown("**Meta Description**")
                        st.code(seo_summary.meta_description, language="text")

                        st.markdown("**H1 Heading**")
                        st.code(seo_summary.h1_heading, language="text")

                    with col2:
                        st.markdown("**Intro Paragraph (for landing page)**")
                        st.write(seo_summary.intro_paragraph)

                        st.markdown("**Target Keywords**")
                        if seo_summary.keywords:
                            st.write(", ".join([f"`{kw}`" for kw in seo_summary.keywords]))
                        else:
                            st.write("No keywords generated.")

                    st.markdown("---")
                else:
                    st.info("SEO summary requires AI copy.")

                # ---------------------------------------------------------
                # 2) PRODUCT HIGHLIGHTS + 3) REVIEW PROS/CONS
                # ---------------------------------------------------------
                st.markdown("## 📦 Product Highlights")

                for idx, p in enumerate(products, start=1):
                    st.markdown(f"### {idx}. {p['title']}")
                    col1, col2 = st.columns([3, 2])

                    with col1:
                        st.write(f"**Price:** {p.get('price','N/A')}")
                        st.write(f"**Rating:** {p.get('rating','N/A')}")

                        if generate_copy and p.get("feature_summary"):
                            fs = p["feature_summary"]
                            st.markdown("#### 🔍 Key Features")
                            key_features = fs.get("key_features") or []
                            for feat in key_features:
                                st.markdown(f"- {feat}")

                            st.markdown(f"**Ideal for:** {fs.get('ideal_for', '')}")
                            st.markdown(f"**Main benefit:** {fs.get('main_benefit', '')}")
                            st.markdown(f"**Call to action:** {fs.get('call_to_action', '')}")
                        else:
                            st.markdown("**AI Marketing Copy:**")
                            st.write(p["summary"])

                        # ------------------ REVIEW SUMMARY ------------------
                        reviews = fetch_reviews_for_product(p)
                        if reviews and generate_copy and OPENAI_API_KEY:
                            with st.spinner("Summarizing customer reviews..."):
                                rv = summarize_reviews(reviews, model=LLM_MODEL)

                            st.markdown("#### ⭐ Review Summary")
                            st.markdown(f"**Overall sentiment:** {rv.overall_sentiment}")

                            pros_col, cons_col = st.columns(2)
                            with pros_col:
                                st.markdown("✅ **Pros**")
                                for pro in rv.pros:
                                    st.markdown(f"- {pro}")
                            with cons_col:
                                st.markdown("⚠️ **Cons**")
                                for con in rv.cons:
                                    st.markdown(f"- {con}")

                            st.markdown(f"**Verdict:** {rv.one_line_verdict}")
                        else:
                            st.caption("Review summary not available (no reviews or AI disabled).")

                    with col2:
                        st.write("**Affiliate Link:**")
                        st.markdown(f"[Open product link]({p['affiliate_link']})")
                        st.code(p["affiliate_link"], language="text")

                    st.markdown("---")
else:
    st.info("👈 Choose a main category and subcategory, then click **Fetch trending products**.")