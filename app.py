import streamlit as st
from diffusers import DiffusionPipeline
import torch

# Cache the model to avoid reloading on every run
@st.cache_resource
def load_model():
    pipe = DiffusionPipeline.from_pretrained("Wan-AI/Wan2.2-TI2V-5B-Diffusers")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    return pipe.to(device)

pipe = load_model()

# Streamlit UI
st.title("🖼️ Wan2.2 Text-to-Image Generator")
prompt = st.text_input("Enter your prompt:", 
                       "Astronaut in a jungle, cold color palette, muted colors, detailed, 8k")

if st.button("Generate Image"):
    with st.spinner("Generating... Please wait."):
        image = pipe(prompt).images[0]
        st.image(image, caption="Generated Image", use_column_width=True)
