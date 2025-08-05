import os
import streamlit as st
from groq import Groq
import textwrap
from typing import List
import urllib.parse
import re
import requests
import time
import logging

# ----------- Logging Setup -----------
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ----------- Configuration & Initialization -----------
st.set_page_config(page_title="Recipe+Image Generator Bot (Free Image)", layout="wide")

GROQ_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_KEY:
    st.error("Missing GROQ_API_KEY in environment.")
    st.stop()

groq_client = Groq(api_key=GROQ_KEY)

# ----------- Utility Functions -----------

def build_recipe_system_prompt():
    return (
        "You are a creative and reliable recipe developer. When given meal type (breakfast, lunch, dinner, sauces), "
        "occasion/festival context, and base ingredients, construct a full recipe tailored to those constraints. "
        "The recipe must include:\n"
        "1. Title.\n"
        "2. Meal type & occasion label.\n"
        "3. Estimated prep time and cook time.\n"
        "4. Ingredients list with quantities scaled for the requested servings.\n"
        "5. Step-by-step numbered instructions.\n"
        "6. Substitutions for any major ingredients (allergens or possible swaps).\n"
        "7. Dietary labels if applicable (e.g., vegetarian, gluten-free).\n"
        "8. A short social-media-ready caption (1-2 sentences) with a hook.\n"
        "9. A concise image description prompt (for food photography or reel) that clearly describes the dish and mood."
    )

def build_recipe_user_prompt(
    meal_type: str,
    occasion: str,
    ingredients: List[str],
    servings: int,
    difficulty: str,
    extra: str,
) -> str:
    ingr_text = ", ".join(ingredients) if ingredients else "no specific ingredient"
    occasion_text = f"for {occasion}" if occasion else ""
    parts = [
        f"Create a {difficulty.lower()} recipe for {meal_type} {occasion_text}, centered on: {ingr_text}.",
        f"Target servings: {servings}.",
    ]
    if extra:
        parts.append(f"Additional guidelines: {extra}.")
    parts.append(
        "Make it vivid, practical, and easy to follow. "
        "Include any cultural or festival relevance if appropriate."
    )
    return " ".join(parts)

def call_groq_recipe(system_prompt: str, user_prompt: str) -> str:
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    response = groq_client.chat.completions.create(
        model="llama3-70b-8192",
        messages=messages,
        max_tokens=1200,
        temperature=0.7,
    )
    return response.choices[0].message.content

def extract_image_prompt_from_recipe(recipe_text: str) -> str:
    lower = recipe_text.lower()
    markers = ["image description prompt:", "image prompt:", "photo prompt:", "image prompt idea:"]
    for m in markers:
        idx = lower.find(m)
        if idx != -1:
            snippet = recipe_text[idx + len(m):].strip()
            parts = snippet.split("\n\n", 1)
            return parts[0].strip().strip('"')
    lines = recipe_text.strip().splitlines()
    title = lines[0] if lines else "Delicious Dish"
    clean_title = re.sub(r"[^a-zA-Z0-9 ,\-]", "", title)
    return f"High-quality photo of {clean_title} prepared beautifully on a rustic plate with natural lighting."

def build_unsplash_url(prompt: str, size: str = "1024x1024") -> str:
    # take up to first 6 words, remove punctuation
    keywords = re.sub(r"[^a-zA-Z0-9\s]", "", prompt).strip()
    words = keywords.split()
    query = ",".join(words[:6]) if words else "food"
    width, height = size.split("x")
    safe_query = urllib.parse.quote(query)
    return f"https://source.unsplash.com/{width}x{height}/?{safe_query},food"

def fetch_final_unsplash_image_url(source_url: str, max_retries: int = 3, backoff_base: float = 0.5) -> str:
    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.get(source_url, timeout=8)
            if resp.status_code == 200:
                return resp.url
            else:
                logger.debug(f"Unsplash returned status {resp.status_code} on attempt {attempt}")
        except Exception as e:
            logger.debug(f"Attempt {attempt} failed fetching Unsplash image: {e}")
        time.sleep(backoff_base * (2 ** (attempt - 1)))
    raise RuntimeError(f"Failed to retrieve image after {max_retries} attempts.")

# ----------- UI Layout -----------

st.title("🍲 Recipe + Free Image Generator Bot (with Image Diagnostics)")

with st.expander("Instructions", expanded=True):
    st.markdown(
        """
        - Choose meal type (breakfast/lunch/dinner/sauces/snack) or leave flexible.
        - Optionally specify an occasion/festival (e.g., Eid, Thanksgiving, Lunar New Year).
        - Provide one or more base ingredients (e.g., chicken, cabbage, chickpeas).
        - Set servings and difficulty.
        - Click **Generate** to get a full recipe and a free relevant image pulled from Unsplash.
        - If the image doesn't appear, diagnostics will show redirect/fallback behavior.
        """
    )

# Preload example values if set
default = {
    "meal_type": "Any",
    "occasion": "",
    "ingredients_raw": "",
    "servings": 4,
    "difficulty": "Easy",
    "extra": "",
}
if "preload" in st.session_state:
    preload = st.session_state.pop("preload")
    default.update(preload)

with st.form("recipe_image_form"):
    col1, col2 = st.columns([2, 1])
    with col1:
        meal_type = st.selectbox(
            "Meal Type",
            ["Breakfast", "Lunch", "Dinner", "Sauces", "Snack", "Any"],
            index=["Breakfast", "Lunch", "Dinner", "Sauces", "Snack", "Any"].index(default["meal_type"])
            if default["meal_type"] in ["Breakfast", "Lunch", "Dinner", "Sauces", "Snack", "Any"]
            else 5,
        )
        occasion = st.text_input(
            "Occasion / Festival (optional)",
            value=default["occasion"],
            placeholder="e.g., Eid, Thanksgiving, Lunar New Year",
        )
        ingredients_raw = st.text_input(
            "Base ingredients (comma separated)",
            value=default["ingredients_raw"],
            placeholder="e.g., chicken, cabbage",
        )
        servings = st.number_input(
            "Servings", min_value=1, max_value=12, value=default["servings"], step=1
        )
        difficulty = st.selectbox(
            "Difficulty",
            ["Easy", "Intermediate", "Advanced"],
            index=["Easy", "Intermediate", "Advanced"].index(default["difficulty"])
            if default["difficulty"] in ["Easy", "Intermediate", "Advanced"]
            else 0,
        )
        extra = st.text_area(
            "Extra instructions / preferences",
            value=default["extra"],
            placeholder="e.g., make it spicy, less oil, vegan twist",
        )
    with col2:
        image_size = st.selectbox("Image size", ["512x512", "768x768", "1024x1024"], index=2)
        show_raw_prompt = st.checkbox("Show derived image prompt", value=True)
    submitted = st.form_submit_button("Generate Recipe + Image")

if submitted:
    ingredients = [i.strip() for i in ingredients_raw.split(",") if i.strip()]
    if not ingredients:
        st.warning("Please supply at least one base ingredient.")
    else:
        with st.spinner("Generating recipe..."):
            system_prompt = build_recipe_system_prompt()
            user_prompt = build_recipe_user_prompt(
                meal_type=meal_type,
                occasion=occasion,
                ingredients=ingredients,
                servings=servings,
                difficulty=difficulty,
                extra=extra,
            )
            recipe_text = call_groq_recipe(system_prompt, user_prompt)

        st.success("Recipe generated")
        st.markdown("## 🍽️ Generated Recipe")
        st.markdown(recipe_text)

        image_prompt = extract_image_prompt_from_recipe(recipe_text)
        st.markdown("### 🖼️ Image Prompt (used to fetch free image)")
        st.code(image_prompt, language="")

        if show_raw_prompt:
            st.markdown("### (Debug) Full prompts sent to LLM")
            st.markdown("**System prompt:**")
            st.text(textwrap.shorten(system_prompt, width=500, placeholder="..."))
            st.markdown("**User prompt:**")
            st.text(textwrap.shorten(user_prompt, width=500, placeholder="..."))

        st.markdown("### 📸 Free Image from Unsplash (best-effort match with diagnostics)")
        unsplash_source_url = build_unsplash_url(image_prompt, size=image_size)
        st.write("Unsplash source URL (click to open):", unsplash_source_url)

        try:
            final_url = fetch_final_unsplash_image_url(unsplash_source_url)
            st.write("Resolved final image URL:", final_url)
            st.image(final_url, caption="Unsplash-sourced illustrative food image", use_container_width=True)
        except Exception as primary_err:
            st.warning(f"Primary Unsplash fetch failed: {primary_err}")
            fallback_query = "delicious food"
            fallback_source = f"https://source.unsplash.com/{image_size}/?{urllib.parse.quote(fallback_query)}"
            st.write("Falling back to generic image. Source URL:", fallback_source)
            try:
                fallback_final = fetch_final_unsplash_image_url(fallback_source)
                st.write("Resolved fallback image URL:", fallback_final)
                st.image(fallback_final, caption="Fallback illustrative food image", use_container_width=True)
            except Exception as fallback_err:
                st.error(f"Fallback image fetch also failed: {fallback_err}")
                st.info("You can copy the image prompt above and paste it into another image generator or open the source URL manually.")

        safe_filename_ingredients = "_".join(re.sub(r"\s+", "_", ing) for ing in ingredients)
        st.download_button(
            "Download Recipe as .txt",
            recipe_text,
            file_name=f"{meal_type}_{safe_filename_ingredients}_recipe.txt",
            mime="text/plain",
        )

# Optional: quick seed examples
st.markdown("---")
st.subheader("Quick Examples")
if st.button("Example: Festival Chicken Feast"):
    st.session_state["preload"] = {
        "meal_type": "Dinner",
        "occasion": "Diwali",
        "ingredients_raw": "chicken, garam masala, yogurt",
        "servings": 6,
        "difficulty": "Intermediate",
        "extra": "Add a hint of saffron, make it rich but balanced",
    }
    st.info("Preset loaded — adjust if needed and click Generate.")
