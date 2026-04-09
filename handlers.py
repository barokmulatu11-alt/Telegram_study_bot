import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)
from database import update_user_state, get_user_state, save_pdf_chunk, init_db, get_user_subjects
from pdf_utils import process_document, fetch_and_parse_pdf
import ai
import random
import urllib.parse
import random

# ---------- STATES FOR UPLOAD FSM ----------
WAIT_PDF, WAIT_SUBJECT, WAIT_UNIT = range(3)

# ---------- STATES FOR QUIZ FSM ----------
WAIT_QUIZ_ANSWER = 3

# ---------- STATES FOR ONBOARDING/SETTINGS ----------
WAIT_ONBOARDING_NAME = 10
WAIT_SETNAME = 11

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    init_db() # Ensure db is generated
    chat_id = update.effective_chat.id
    user_state = get_user_state(chat_id)
    
    if user_state.get("preferred_name"):
        name = user_state["preferred_name"]
        welcome_msg = (
            f"**Welcome back, {name}! 📚**\n\n"
            "Ready to resume your studies? Let's get you started 👇"
        )
        keyboard = [
            [InlineKeyboardButton("📄 Upload PDF", callback_data="start_upload"),
             InlineKeyboardButton("🚀 Start Studying", callback_data="list_subjects")],
            [InlineKeyboardButton("📅 Schedule", callback_data="sched_menu"),
             InlineKeyboardButton("❓ Help", callback_data="start_help")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(welcome_msg, reply_markup=reply_markup, parse_mode="Markdown")
        return ConversationHandler.END
    else:
        await update.message.reply_text("Hey! What should I call you? 😊")
        return WAIT_ONBOARDING_NAME

async def receive_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    name = update.message.text.strip()
    
    from database import update_user_name
    update_user_name(chat_id, name)
    
    await update.message.reply_text(f"Nice to meet you, {name}! 📚\nI’m glad you’re here.")
    
    import asyncio
    await asyncio.sleep(0.6)
    
    intro_msg = (
        "I can help you study from your PDFs, break down topics, and test your understanding.\n\n"
        "Let’s get you started 👇"
    )
    
    keyboard = [
        [InlineKeyboardButton("📄 Upload PDF", callback_data="start_upload"),
         InlineKeyboardButton("🚀 Start Studying", callback_data="list_subjects")],
        [InlineKeyboardButton("📅 Schedule", callback_data="sched_menu"),
         InlineKeyboardButton("❓ Help", callback_data="start_help")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(intro_msg, reply_markup=reply_markup, parse_mode="Markdown")
    return ConversationHandler.END

async def setname_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Sure! What would you like me to call you instead? 😊")
    return WAIT_SETNAME

async def setname_receive(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    name = update.message.text.strip()
    
    from database import update_user_name
    update_user_name(chat_id, name)
    
    await update.message.reply_text(f"Alright, I'll call you {name} from now on! 😊")
    return ConversationHandler.END


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_msg = (
        "📚 **Commands:**\n"
        "`/start` - Restart the bot\n"
        "`/upload` - Upload a new PDF\n"
        "`/study` - Open the study menu\n"
        "`/schedule` - Generate a 1-week study plan\n"
        "`/ask <question>` - Ask a specific question about your active PDF\n"
        "`/done` - Finish studying for the day\n"
    )
    await update.message.reply_text(help_msg, parse_mode="Markdown")

async def done_studying(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    state = get_user_state(chat_id)
    update_user_state(chat_id, subject="", unit="") # Reset context
    
    name = state.get("preferred_name", "")
    name_str = f", {name}" if name else ""
    
    msg = random.choice(["Hard work pays off 💪", "Awesome session 🤓", "You're doing great! 🌟"])
    await update.message.reply_text(f"Session closed. {msg}{name_str}")
    return ConversationHandler.END

# ----------------- UPLOAD FSM -----------------
async def upload_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("📂 Please send me the PDF or ZIP file you want to study.")
    return WAIT_PDF

async def upload_start_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("📂 Please send me the PDF or ZIP file you want to study.")
    return WAIT_PDF

async def receive_pdf(update: Update, context: ContextTypes.DEFAULT_TYPE):
    file_name = update.message.document.file_name.lower()
    if not (file_name.endswith('.pdf') or file_name.endswith('.zip')):
        await update.message.reply_text("❌ Please upload a valid .pdf or .zip file.")
        return WAIT_PDF

    # Telegram bots can only download files up to 20MB
    if update.message.document.file_size > 20 * 1024 * 1024:
        await update.message.reply_text("❌ This file is too large! Telegram limits bots to downloading files under 20MB. Please zip or split your files and try again.")
        return WAIT_PDF

    try:
        file = await update.message.document.get_file()
        file_path = update.message.document.file_name
        await file.download_to_drive(file_path)
    except Exception as e:
        await update.message.reply_text(f"❌ Failed to download file: {str(e)}")
        return WAIT_PDF
    
    context.user_data['temp_file_path'] = file_path
    context.user_data['temp_file_id'] = update.message.document.file_id
    await update.message.reply_text("✅ File received! What Subject is this for? (e.g., Biology, History)")
    return WAIT_SUBJECT

async def receive_subject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['temp_subject'] = update.message.text
    await update.message.reply_text("Great! Now, what Unit or Topic name is this? (e.g., Unit 1, Intro to Cells)")
    return WAIT_UNIT

async def receive_unit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    unit = update.message.text
    subject = context.user_data['temp_subject']
    file_path = context.user_data['temp_file_path']
    file_id = context.user_data.get('temp_file_id')
    chat_id = update.effective_chat.id
    
    try:
        from database import save_telegram_file
        save_telegram_file(chat_id, file_path, subject, unit, file_id)
        update_user_state(chat_id, subject=subject, unit=unit)
        os.remove(file_path) # Safe Local Cleanup
        
        await update.message.reply_text(
            f"🎉 Success! Uploaded securely to **Telegram Native Cloud** under **{subject} - {unit}**.\n\n"
            f"You are now ready to hit `/study`!",
            parse_mode="Markdown"
        )
    except Exception as e:
        await update.message.reply_text(f"⚠️ Failed to process file: {str(e)}")
        
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ Action cancelled.")
    return ConversationHandler.END

# ----------------- MY FILES CLOUD HUB -----------------
async def myfiles_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    from database import get_user_telegram_files
    files = get_user_telegram_files(chat_id)
    
    if not files:
        await update.message.reply_text("You haven't stored any files globally in the cloud yet!")
        return
        
    text = "📁 **Your Telegram Cloud Archive**\n\nSelect a previously uploaded file to swap subjects instantly without re-uploading:"
    keyboard = []
    
    for f in files[:8]: # Show last 8 to avoid Telegram keyboard length errors
        label = f"{f['subject']} - {f['unit']}"
        keyboard.append([InlineKeyboardButton(label, callback_data=f"set_sub_{f['subject']}")])
        
    keyboard.append([InlineKeyboardButton("« Back", callback_data="start_back")])
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

# ----------------- STUDY MENU -----------------
async def study_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    state = get_user_state(chat_id)
    
    if not state["subject"]:
        await update.message.reply_text("You haven't uploaded anything yet! Use `/upload` first.")
        return
        
    text = f"📚 **Active Profile:** {state['subject']} - {state['unit']}\n\nWhat would you like to do?"
    
    keyboard = [
        [InlineKeyboardButton("📝 Summarize", callback_data="study_summarize")],
        [InlineKeyboardButton("🧠 Explain Concept", callback_data="study_explain")],
        [InlineKeyboardButton("❓ Take a Quiz", callback_data="quiz_start_root")],
        [InlineKeyboardButton("🗂️ Flashcards", callback_data="fc_start_root")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if update.message:
        await update.message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    else:
        await update.callback_query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")

# ----------------- CALLBACK HANDLER -----------------
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    chat_id = update.effective_chat.id
    
    if data == "start_help":
        return await help_command(update, context)
    elif data == "list_subjects":
        subjects = get_user_subjects(chat_id)
        if not subjects:
            await query.edit_message_text("You have not uploaded any subjects yet! Use `/upload` first.", parse_mode="Markdown")
            return
        
        # Build dynamic subject buttons
        subject_keyboard = []
        for s in subjects:
            subject_keyboard.append([InlineKeyboardButton(s, callback_data=f"set_sub_{s}")])
        subject_keyboard.append([InlineKeyboardButton("« Back", callback_data="start_back")])
        
        await query.edit_message_text("📚 **Which subject would you like to study today?**", reply_markup=InlineKeyboardMarkup(subject_keyboard), parse_mode="Markdown")
        return
        
    elif data == "start_back":
        return await start(update, context)
        
    elif data.startswith("set_sub_"):
        chosen_subject = data.split("set_sub_")[1]
        update_user_state(chat_id, subject=chosen_subject)
        await query.edit_message_text(f"✅ Active Subject set to: **{chosen_subject}**.\n\nYou can now use `/study` or `/schedule`!", parse_mode="Markdown")
        return
        
    user_state = get_user_state(chat_id)
    # Wait for document to securely stream down from telegram
    await query.edit_message_text("📥 Streaming document securely from cloud memory... please hold!")
    pdf_text = await fetch_and_parse_pdf(chat_id, user_state['subject'], user_state['unit'], context.bot)
    
    if not pdf_text:
        await query.edit_message_text("Error: Could not retrieve PDF content from database.")
        return

    # Summarize Modes
    if data == "study_summarize":
        keyboard = [
            [InlineKeyboardButton("Short", callback_data="sum_Short")],
            [InlineKeyboardButton("Detailed", callback_data="sum_Detailed")],
            [InlineKeyboardButton("Bullet Notes", callback_data="sum_Bullets")],
            [InlineKeyboardButton("« Back", callback_data="study_back")]
        ]
        await query.edit_message_text("Choose Summary Detail Level:", reply_markup=InlineKeyboardMarkup(keyboard))
    elif data.startswith("sum_"):
        detail = data.split("_")[1]
        await query.edit_message_text(f"⏳ Generating {detail} summary...")
        text_out = ai.generate_summary(pdf_text, detail)

        keyboard = [[InlineKeyboardButton("« Back to Menu", callback_data="study_back")]]
        await query.edit_message_text(f"**📝 Summary ({detail}):**\n\n{text_out}", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

    # Explain Modes
    elif data == "study_explain":
        keyboard = [
            [InlineKeyboardButton("Beginner (ELI5)", callback_data="exp_Beginner")],
            [InlineKeyboardButton("Intermediate", callback_data="exp_Intermediate")],
            [InlineKeyboardButton("Advanced", callback_data="exp_Advanced")],
            [InlineKeyboardButton("« Back", callback_data="study_back")]
        ]
        await query.edit_message_text("Choose Explanation Difficulty:", reply_markup=InlineKeyboardMarkup(keyboard))
    elif data.startswith("exp_"):
        diff = data.split("_")[1]
        await query.edit_message_text(f"⏳ Generating {diff} explanation...")
        text_out = ai.generate_explanation(pdf_text, diff)
                
        keyboard = [[InlineKeyboardButton("« Back to Menu", callback_data="study_back")]]
        await query.edit_message_text(f"**🧠 Explanation ({diff}):**\n\n{text_out}", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

    elif data == "study_back":
        await study_menu(update, context)

# ----------------- ASK ANYTHING / SCHEDULE STUBS -----------------
async def ask_anything(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user_state = get_user_state(chat_id)
    
    if not user_state["subject"]:
        await update.message.reply_text("You need to `/upload` a PDF first!")
        return
        
    if not context.args:
        await update.message.reply_text("Please provide your question! Usage: `/ask What is photosynthesis?`")
        return
        
    q = " ".join(context.args)
    await update.message.reply_text("📥 Fetching document from cloud...")
    pdf_text = await fetch_and_parse_pdf(chat_id, user_state['subject'], user_state['unit'], context.bot)
    
    if not pdf_text:
        await update.message.reply_text("Error: Document corrupted or dropped from cloud.")
        return
    
    await update.message.reply_text("🤔 Thinking...")
    res = ai.ask_anything(pdf_text, q)
    await update.message.reply_text(f"**Answer:**\n\n{res}", parse_mode="Markdown")
