import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Path setup
sys.path.insert(0, str(Path(__file__).parent.parent))

from config import GEMINI_API_KEY

try:
    import google.generativeai as genai
    genai.configure(api_key=GEMINI_API_KEY)
    
    # Try gemini-2.5-flash
    model_name = "gemini-2.5-flash"
    print(f"Testing model: {model_name}")
    model = genai.GenerativeModel(model_name)
    response = model.generate_content("Say 'Hello' in exactly 5 characters.")
    print("Response text:", repr(response.text))
except Exception as e:
    import traceback
    traceback.print_exc()
