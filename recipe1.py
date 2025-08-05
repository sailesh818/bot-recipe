import streamlit as st
from groq import Groq
import os

API_KEY = os.getenv("GROQ_API_KEY")
if not API_KEY:
    st.error("GROQ_API_KEY not found in environment. Please set it before continuing.")
    st.stop()

groq_client = Groq(api_key=API_KEY)

# assuming groq_client already initialized as in your existing code
# reuse st.session_state.messages or have a separate flow for recipe generation

st.markdown("## Recipe Generator")

with st.form("recipe_form"):
    cuisine = st.text_input("Cuisine (e.g., Italian, Thai, Mexican)", value="Italian")
    main_ingredient = st.text_input("Main ingredient (e.g., chicken, tofu, mushrooms)", value="chicken")
    dietary = st.text_input("Dietary restrictions / preferences (comma separated, e.g., gluten-free, dairy-free, vegetarian)", value="gluten-free")
    servings = st.number_input("Servings", min_value=1, max_value=12, value=4, step=1)
    difficulty = st.selectbox("Difficulty", ["Easy", "Intermediate", "Advanced"])
    prep_time = st.text_input("Max prep time (optional, e.g., 20 minutes)", placeholder="e.g., 30 minutes")
    extra_notes = st.text_area("Extra instructions (optional)", help="E.g., make it kid-friendly, low sodium, spicy, etc.")
    submit = st.form_submit_button("Generate Recipe")

def build_recipe_prompt(cuisine, main_ingredient, dietary, servings, difficulty, prep_time, extra_notes):
    parts = [
        f"Create a {difficulty.lower()} {cuisine} recipe centered on {main_ingredient}.",
        f"Make it suitable for: {dietary or 'no special restrictions'}.",
        f"Target servings: {servings}.",
    ]
    if prep_time:
        parts.append(f"Keep prep time to around {prep_time}.")
    if extra_notes:
        parts.append(f"Additional instructions: {extra_notes}.")

    parts.append(
        "Include: \n"
        "- Recipe title.\n"
        "- Estimated prep time and cook time.\n"
        "- Ingredients list with precise quantities scaled to the servings.\n"
        "- Step-by-step cooking instructions (numbered).\n"
        "- Substitutions for major allergens or common swaps.\n"
        "- Dietary labels (e.g., vegetarian, gluten-free) as applicable.\n"
        "- Approximate nutrition per serving (calories, protein, carbs, fat).\n"
        "- A short 1-2 sentence social-media caption with a hook to promote the recipe."
    )

    prompt = " ".join(parts)
    return prompt

if submit:
    if not main_ingredient.strip():
        st.warning("Please specify a main ingredient.")
    else:
        user_prompt = build_recipe_prompt(
            cuisine=cuisine,
            main_ingredient=main_ingredient,
            dietary=dietary,
            servings=servings,
            difficulty=difficulty,
            prep_time=prep_time,
            extra_notes=extra_notes
        )

        # Optional: keep a separate conversation history for recipes
        recipe_messages = [
            {"role": "system", "content":
             "You are a helpful recipe developer. Return well-structured, complete recipes as requested."},
            {"role": "user", "content": user_prompt}
        ]

        try:
            with st.spinner("Generating recipe..."):
                response = groq_client.chat.completions.create(
                    model="llama3-70b-8192",
                    messages=recipe_messages,
                    max_tokens=1000,
                    temperature=0.7
                )
                recipe_text = response.choices[0].message.content
        except Exception as e:
            st.error(f"Recipe generation failed: {e}")
            recipe_text = None

        if recipe_text:
            st.markdown("### Generated Recipe")
            st.markdown(recipe_text)

            # Optionally: allow user to copy to a template or convert to social post
            if st.button("Use caption in Social Media Generator"):
                # simplistic: append the short caption part to the post bot's messages
                # you could parse out the caption more robustly with regex if needed
                st.session_state.messages.append({"role": "user", "content": f"Generate social media copy based on this recipe:\n{recipe_text}"})
                st.success("Caption queued for the social media assistant.")
