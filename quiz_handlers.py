import ai
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from database import get_user_state
from pdf_utils import fetch_and_parse_pdf

# --- ENTRY POINT FROM MAIN MENU ---
async def start_quiz_setup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    # Initialize setup dictionary
    context.user_data['quiz_setup'] = {"num": 5, "type": "Multiple Choice", "diff": "Medium"}
    
    keyboard = [
        [InlineKeyboardButton("5", callback_data="quizset_q_5"),
         InlineKeyboardButton("10", callback_data="quizset_q_10"),
         InlineKeyboardButton("15", callback_data="quizset_q_15")],
        [InlineKeyboardButton("20", callback_data="quizset_q_20"),
         InlineKeyboardButton("25", callback_data="quizset_q_25")],
        [InlineKeyboardButton("« Back to Menu", callback_data="study_back")]
    ]
    await query.edit_message_text("⚙️ **Quiz Setup (1/3)**\n\nHow many questions would you like?", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def handle_quiz_setup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    
    setup = context.user_data.get('quiz_setup', {})
    
    # Handle Step 1 -> Go to Step 2
    if data.startswith("quizset_q_"):
        setup['num'] = int(data.split("_")[2])
        keyboard = [
            [InlineKeyboardButton("Multiple Choice", callback_data="quizset_t_MCQ")],
            [InlineKeyboardButton("True / False", callback_data="quizset_t_TF")],
            [InlineKeyboardButton("Mixed", callback_data="quizset_t_Mixed")],
            [InlineKeyboardButton("« Back", callback_data="quiz_start_root")]
        ]
        await query.edit_message_text(f"⚙️ **Quiz Setup (2/3)**\n*Questions: {setup['num']}*\n\nWhich question format do you prefer?", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
        
    # Handle Step 2 -> Go to Step 3
    elif data.startswith("quizset_t_"):
        t = data.split("_")[2]
        setup['type'] = "Multiple Choice" if t == "MCQ" else "True/False" if t == "TF" else "Mixed"
        
        keyboard = [
            [InlineKeyboardButton("🟢 Easy", callback_data="quizset_d_Easy")],
            [InlineKeyboardButton("🟡 Medium", callback_data="quizset_d_Medium")],
            [InlineKeyboardButton("🔴 Hard", callback_data="quizset_d_Hard")],
            [InlineKeyboardButton("« Back", callback_data="quiz_start_root")]
        ]
        await query.edit_message_text(f"⚙️ **Quiz Setup (3/3)**\n*Format: {setup['type']}*\n\nChoose the difficulty:", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

    # Handle Step 3 -> Build Quiz!
    elif data.startswith("quizset_d_"):
        setup['diff'] = data.split("_")[2]
        context.user_data['quiz_setup'] = setup
        await _generate_and_start_quiz(update, context)

async def _generate_and_start_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    chat_id = update.effective_chat.id
    setup = context.user_data['quiz_setup']
    
    user_state = get_user_state(chat_id)
    
    await query.edit_message_text(f"⏳ Generating {setup['num']} {setup['diff']} {setup['type']} questions... This may take up to 20 seconds. (Fetching cloud file...)")
    pdf_text = await fetch_and_parse_pdf(chat_id, user_state['subject'], user_state['unit'], context.bot)
    
    if not pdf_text:
        await query.edit_message_text("❌ Cloud fetch failed. File may be corrupted.")
        return
    
    q_data = ai.generate_quiz(pdf_text, num_questions=setup['num'], q_type=setup['type'], difficulty=setup['diff'])
    
    if not q_data:
        await query.edit_message_text("❌ Failed to generate the quiz. The AI might not have understood the document, or the format failed. Try reducing the question count.")
        return
        
    # Initialize the Live Quiz Session
    context.user_data['quiz'] = {
        'questions': q_data,
        'index': 0,
        'score': 0,
        'total': len(q_data)
    }
    
    await _render_active_question(update, context)

async def _render_active_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    quiz = context.user_data.get('quiz', None)
    if not quiz or quiz['index'] >= quiz['total']:
        return await render_quiz_summary(update, context)
        
    idx = quiz['index']
    q = quiz['questions'][idx]
    
    text = f"**❓ Question {idx + 1} of {quiz['total']}**\n\n{q['question']}"
    
    keyboard = []
    # Build dynamic buttons
    # A=0, B=1, C=2, D=3
    letters = ["A", "B", "C", "D"]
    if len(q['options']) == 2 and "true" in str(q['options']).lower(): # T/F
        keyboard.append([
            InlineKeyboardButton("✅ True", callback_data="quizans_0"),
            InlineKeyboardButton("❌ False", callback_data="quizans_1")
        ])
    else: # MCQ
        for i, opt in enumerate(q['options']):
            lbl = f"{letters[i]}) {opt}" if i < 4 else opt
            keyboard.append([InlineKeyboardButton(lbl, callback_data=f"quizans_{i}")])
            
    keyboard.append([InlineKeyboardButton("⏹ End Quiz Early", callback_data="quizctrl_end")])
    
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def handle_quiz_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    
    quiz = context.user_data.get('quiz', None)
    if not quiz:
        await query.edit_message_text("Error: No active quiz session found.")
        return
        
    idx = quiz['index']
    q = quiz['questions'][idx]
    selected_idx = int(data.split("_")[1])
    correct_idx = int(q['answer'])
    
    is_correct = (selected_idx == correct_idx)
    if is_correct:
        quiz['score'] += 1
        header = "✅ **Correct!**"
    else:
        header = "❌ **Incorrect.**"
        
    correct_text = q['options'][correct_idx]
    
    text = (
        f"{header}\n\n"
        f"**Question:** {q['question']}\n\n"
        f"**Correct Answer:** {correct_text}\n\n"
        f"**Explanation:** {q['explanation']}\n\n"
        f"*Current Score: {quiz['score']} / {idx + 1}*"
    )
    
    quiz['index'] += 1 # Advance pointer
    
    keyboard = [
        [InlineKeyboardButton("⏭ Next Question", callback_data="quizctrl_next")],
        [InlineKeyboardButton("⏹ End Quiz", callback_data="quizctrl_end")]
    ]
    if quiz['index'] >= quiz['total']:
         keyboard = [[InlineKeyboardButton("🏁 See Final Score", callback_data="quizctrl_end")]]
         
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def handle_quiz_control(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    
    if data == "quizctrl_next":
        await _render_active_question(update, context)
    elif data == "quizctrl_end":
        await render_quiz_summary(update, context)

async def render_quiz_summary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    quiz = context.user_data.get('quiz', None)
    if not quiz:
        return
    
    chat_id = update.effective_chat.id
    state = get_user_state(chat_id)
    name = state.get("preferred_name", "")
    name_str = f", {name}" if name else ""
    
    score = quiz['score']
    total = quiz['index'] # Use completed questions as total to allow safe early exits
    if total == 0: total = 1 
    pct = int((score / total) * 100)
    
    if pct >= 90: msg = f"Absolutely incredible{name_str}! 🏆"
    elif pct >= 70: msg = f"Great job{name_str}! Keep it up! 🌟"
    elif pct >= 50: msg = f"Good effort{name_str}! A little more practice and you've got this! 📚"
    else: msg = f"Keep practicing{name_str}! You can do it! 💪"
    
    text = (
        f"🏁 **Quiz Finished!**\n\n"
        f"**Final Score:** {score} / {total} ({pct}%)\n"
        f"{msg}\n\n"
        f"*(You're doing great. Let's keep exploring!)*"
    )
    
    # Optional: cleanup state
    context.user_data['quiz'] = None 
    
    keyboard = [[InlineKeyboardButton("« Back to Menu", callback_data="study_back")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
