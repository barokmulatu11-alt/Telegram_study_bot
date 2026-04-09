import warnings
warnings.filterwarnings("ignore", category=FutureWarning)
from ai_manager import ai_manager_instance
import json
import re

def _get_response(prompt):
    try:
        response_text = ai_manager_instance.generate_content(prompt)
        return response_text
    except Exception as e:
        print(f"AI System fully failed. Trace: {e}")
        return "⚠️ Service is busy, please try again in a moment"

def _parse_json(response_text):
    """Safely extracts and parses JSON even if wrapped in markdown backticks."""
    try:
        match = re.search(r'```(?:json)?\s*(.*?)\s*```', response_text, re.DOTALL)
        text = match.group(1) if match else response_text
        return json.loads(text.strip())
    except json.JSONDecodeError as e:
        print(f"Failed to decode JSON from AI: {e} | Text: {response_text[:100]}...")
        return None

def generate_summary(text, detail_level="Short"):
    if detail_level == "Detailed":
        prompt = f"Provide a comprehensive, highly detailed summary of the following text:\n\n{text[:50000]}"
    elif detail_level == "Short":
        prompt = f"Provide a brief, 3-4 sentence summary of the following text:\n\n{text[:50000]}"
    else: # Bullet Notes
        prompt = f"Extract the key points from the following text and present them as concise bullet notes:\n\n{text[:50000]}"
    return _get_response(prompt)

def generate_explanation(text, difficulty="Beginner"):
    if difficulty == "Beginner":
        base_prompt = "Explain the core concepts in the following text as if I am 10 years old. Use simple words and fun analogies."
    elif difficulty == "Intermediate":
        base_prompt = "Explain the concepts in the following text for a high school student. Be clear but do not oversimplify the facts."
    else: # Advanced
        base_prompt = "Provide an advanced, university-level breakdown of the concepts in the following text. Highlight nuances and technical details."
        
    prompt = f"{base_prompt}\n\nSource Material:\n{text[:50000]}"
    return _get_response(prompt)

def generate_quiz(text, num_questions=5, q_type="Multiple Choice", difficulty="Medium"):
    prompt = f"""
    Create exactly {num_questions} quiz questions.
    Question Type: {q_type}
    Difficulty: {difficulty}
    
    You MUST output ONLY a valid JSON array of objects. Do not add introductory text.
    Each object must exactly match this format:
    {{
        "question": "The question text",
        "options": ["Option 1", "Option 2", "Option 3", "Option 4"], // Provide exactly 4 options for Multiple Choice, or exactly ["True", "False"] for True/False. Do NOT prefix with A,B,C,D.
        "answer": 0, // The INTEGER INDEX of the correct option in the array (0 to 3)
        "explanation": "Short, encouraging explanation of why this answer is correct."
    }}
    
    Source Material:\n{text[:50000]}
    """
    res = _get_response(prompt)
    return _parse_json(res)

def generate_flashcards(text, num_cards=5):
    prompt = f"""
    Create exactly {num_cards} flashcards based on this material.
    
    You MUST output ONLY a valid JSON array of objects. Do not add introductory text.
    Each object must exactly match this format:
    {{
        "front": "The concept, term, or question",
        "back": "The detailed explanation or answer for the back of the card"
    }}
    
    Source Material:\n{text[:50000]}
    """
    res = _get_response(prompt)
    return _parse_json(res)

def generate_study_schedule(text):
    prompt = f"Acting as an encouraging personal study assistant, generate a 1-Week Study Schedule based on the following material. Break it down day-by-day (Day 1, Day 2... Day 7) detailing exactly what sections to review and practice each day. Use emojis and bold text nicely:\n\n{text[:50000]}"
    return _get_response(prompt)

def ask_anything(text, question):
    prompt = f"Using ONLY the following source material, answer the user's question.\n\nSource Material:\n{text[:50000]}\n\nQuestion: {question}"
    return _get_response(prompt)
