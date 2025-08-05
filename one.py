import os
import streamlit as st
import requests

# Get API key from environment variables
api_key = os.getenv("GROQ_API_KEY")

st.title("Groq API Test (without openai package)")

prompt = st.text_area("Enter your prompt here:", "Say hello from Groq API!")

if st.button("Send Prompt"):
    if not api_key:
        st.error("API key not found. Please set GROQ_API_KEY in your environment.")
    else:
        with st.spinner("Calling Groq API..."):
            try:
                url = "https://api.groq.com/openai/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                }
                data = {
                    "model": "llama3-70b-8192",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 100,
                }
                response = requests.post(url, headers=headers, json=data)
                response.raise_for_status()
                result = response.json()
                reply = result['choices'][0]['message']['content']
                st.success("Response received:")
                st.write(reply)
            except Exception as e:
                st.error(f"API call failed: {e}")
