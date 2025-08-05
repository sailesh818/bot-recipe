import os
import streamlit as st
import pandas as pd
from groq import Groq
from datetime import datetime
import io

# --- Init client safely ---
API_KEY = os.getenv("GROQ_API_KEY")
if not API_KEY:
    st.error("GROQ_API_KEY not found in environment. Please set it before continuing.")
    st.stop()

groq_client = Groq(api_key=API_KEY)

# --- Helpers ---
def trim_messages(messages, max_tokens=3000, keep_system=True):
    # naive trimming: keep system + last 10 user/assistant pairs
    if keep_system and messages and messages[0]["role"] == "system":
        core = [messages[0]]
        others = messages[1:]
    else:
        core = []
        others = messages[:]
    # keep last 10 exchanges (~20 entries)
    trimmed = core + others[-20:]
    return trimmed

def build_social_prompt(platform, post_type, recipe_name, key_ingredients, tone, extra_instructions=""):
    platform_guidance = {
        "Instagram": "Include line breaks, use up to 30 relevant hashtags, and keep caption engaging. Mention saving/saving for later or tagging a friend.",
        "X": "Keep under 280 characters if possible, make it snappy, use 2-3 hashtags, and include an emoji or hook.",
        "Facebook": "Slightly longer, friendly tone, include a question to boost engagement and a link placeholder.",
        "TikTok": "Short caption, include trending-sounding phrase, and suggest a hook in first 3 words."
    }.get(platform, "Make it engaging for social media with relevant hashtags.")

    post_type_prompt = {
        "Recipe Highlight": f"Showcase the recipe '{recipe_name}' with its key ingredients: {', '.join(key_ingredients)}.",
        "Cooking Tip": f"Provide a cooking tip related to {recipe_name} or its ingredients ({', '.join(key_ingredients)}).",
        "Promotional": f"Promote the recipe '{recipe_name}'—encourage clicks/visits to the site, maybe with urgency or value.",
        "Engagement Question": f"Pose a question to followers about their preferences or experiences related to '{recipe_name}'."
    }.get(post_type, "")

    prompt = f"""
You are a social media content assistant for a food/recipe brand called "Our Foods Recipes".
Task: Generate a social media post tailored for {platform}. {platform_guidance}

Post type: {post_type}. {post_type_prompt}
Tone: {tone}.
Include:
- Main caption (with a hook first).
- A short version suitable for stories or reels.
- Suggested hashtags (comma separated, platform-appropriate).
- Call to action (e.g., "Try it today", "Visit the link", "Tag a friend").
- A concise prompt idea for an accompanying image or video (for reels/Instagram/TikTok) that matches the recipe.

Extra instructions: {extra_instructions}
Produce the output as clearly labeled sections.
"""
    return prompt.strip()

# --- Session state setup ---
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "system", "content":
         "You are a creative social media assistant for a food/recipe site. Help generate engaging, platform-tailored post copy (captions, hashtags, CTAs, short versions) based on given recipes. Always ask follow-ups if insufficient detail is provided."}
    ]
if "history" not in st.session_state:
    st.session_state.history = []  # keep structured records of generated posts

st.title("Social Media Post Bot — Our Foods Recipes")

with st.sidebar:
    st.header("Post Parameters")
    platform = st.selectbox("Platform", ["Instagram", "X", "Facebook", "TikTok"])
    post_type = st.selectbox("Post type", ["Recipe Highlight", "Cooking Tip", "Promotional", "Engagement Question"])
    tone = st.selectbox("Tone", ["Friendly", "Excited", "Informal", "Professional", "Warm & Homey"])
    recipe_name = st.text_input("Recipe name", placeholder="e.g., Spicy Garlic Shrimp")
    key_ingredients = st.text_input("Key ingredients (comma separated)", placeholder="e.g., shrimp, garlic, chili flakes")
    extra = st.text_area("Extra instructions (optional)", help="E.g., mention a seasonal angle, dietary note, or upcoming sale.")

# Build structured user prompt
if st.button("Generate Social Media Post"):
    if not recipe_name.strip():
        st.warning("Please provide a recipe name.")
    else:
        ingredients_list = [i.strip() for i in key_ingredients.split(",") if i.strip()]
        constructed_prompt = build_social_prompt(
            platform=platform,
            post_type=post_type,
            recipe_name=recipe_name,
            key_ingredients=ingredients_list or ["your main ingredients"],
            tone=tone,
            extra_instructions=extra
        )
        # Append to messages, trim to keep context concise
        st.session_state.messages.append({"role": "user", "content": constructed_prompt})
        trimmed = trim_messages(st.session_state.messages)
        try:
            with st.spinner("Generating post..."):
                response = groq_client.chat.completions.create(
                    model="llama3-70b-8192",
                    messages=trimmed,
                    max_tokens=800,
                    temperature=0.7
                )
                reply = response.choices[0].message.content
        except Exception as e:
            st.error(f"Error from Groq API: {e}")
        else:
            st.session_state.messages = trimmed + [{"role": "assistant", "content": reply}]
            st.markdown("### Generated Post")
            st.markdown(reply)

            # Save structured record
            st.session_state.history.append({
                "timestamp": datetime.utcnow().isoformat(),
                "platform": platform,
                "post_type": post_type,
                "tone": tone,
                "recipe_name": recipe_name,
                "key_ingredients": ", ".join(ingredients_list),
                "extra_instructions": extra,
                "generated_copy": reply
            })

# Show history / export
if st.session_state.history:
    st.markdown("---")
    st.subheader("Generated Post History")
    df = pd.DataFrame(st.session_state.history)
    # display a trimmed version
    st.data_editor(df[["timestamp", "platform", "post_type", "recipe_name"]], disabled=True)

    # Full history download
    buffer = io.StringIO()
    df.to_csv(buffer, index=False)
    buffer.seek(0)
    st.download_button(
        "Download full history CSV",
        buffer.getvalue(),
        file_name="social_post_history.csv",
        mime="text/csv"
    )

# Optional: free-form chat for other questions
st.markdown("---")
st.subheader("Free-form Assistant Chat")
for msg in st.session_state.messages[1:]:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Ask anything else (e.g., 'Give me 5 caption ideas for a summer salad')"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            trimmed = trim_messages(st.session_state.messages)
            try:
                response = groq_client.chat.completions.create(
                    model="llama3-70b-8192",
                    messages=trimmed,
                    max_tokens=600,
                    temperature=0.7
                )
                reply = response.choices[0].message.content
            except Exception as e:
                st.error(f"API error: {e}")
                reply = ""
    if reply:
        st.markdown(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})
