from sqlalchemy import false

from config import GOOGLE_API_KEY

from google import genai

client = genai.Client(
    api_key=GOOGLE_API_KEY
)


def generate_resolution(prompt: str) -> str:
    """
    Sends a prompt to Gemini and returns the generated response.
    """

    try:
        print(f"Sending prompt to Gemini: {prompt}")
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )
        print("Received response from Gemini", response)
        print("This is the end")
        return response

    except Exception as e:
        print(f"Gemini Error: {e}")
        raise