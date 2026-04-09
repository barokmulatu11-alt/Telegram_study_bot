from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
import database

# ----------------- FUN FACT -----------------
async def fun_fact_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _send_fun_fact(update)

async def fun_fact_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await _send_fun_fact(update, query_mode=True)

async def _send_fun_fact(update: Update, query_mode=False):
    msg = update.callback_query.message if query_mode else update.message
    if not query_mode:
        loading = await msg.reply_text("🤔 Thinking of a good one...")
    else:
        await update.callback_query.edit_message_text("🤔 Thinking of a good one...")
        loading = update.callback_query.message
        
    from ai_manager import ai_manager_instance
    try:
        fact = ai_manager_instance.generate_content("Give me a single, short, fascinating random fun fact. It can be about History, Animals, Science, Movies, Games, or Space. Just drop the fact directly without any intro text. Do not put quotes around it.")
    except Exception:
        fact = "Did you know? Honey never spoils! Archaeologists have found pots of honey in ancient Egyptian tombs that are over 3,000 years old and still perfectly edible."
        
    text = f"🎲 **Fun Fact:**\n\n{fact}"
    keyboard = [[InlineKeyboardButton("🔁 Another Fact", callback_data="ef_fact")]]
    
    if query_mode:
        await update.callback_query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    else:
        await loading.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")


# ----------------- FORGET -----------------
async def forget_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = "⚠️ **Warning**\n\nThis will permanently delete all your uploaded files (from Cloud Storage and databases) and wipe your entire quiz/schedule history.\n\nAre you sure?"
    keyboard = [
        [InlineKeyboardButton("✅ Yes, delete everything", callback_data="ef_forget_yes")],
        [InlineKeyboardButton("❌ Cancel", callback_data="ef_forget_no")]
    ]
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def forget_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    
    if data == "ef_forget_no":
        await query.edit_message_text("❌ Action cancelled. Your data is safe! 😊")
        return
        
    if data == "ef_forget_yes":
        await query.edit_message_text("⏳ Wiping your data securely from the Cloud and internal storage... please wait.")
        chat_id = update.effective_chat.id
        database.clear_user_data(chat_id)
        await query.edit_message_text("🧹 **Your data has been successfully cleared.**\n\nHope to see you around again! (Use `/start` if you want to start fresh).", parse_mode="Markdown")


# ----------------- CONTACT -----------------
async def contact_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = "📞 How would you like to contact the developer?"
    keyboard = [
        [InlineKeyboardButton("💬 Telegram", callback_data="ef_contact_tg"),
         InlineKeyboardButton("📱 Phone Number", callback_data="ef_contact_ph")]
    ]
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def contact_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    
    if data == "ef_contact_tg":
        await query.edit_message_text("💬 **Developer Telegram:**\n\n[@b_rey123](https://t.me/b_rey123)", parse_mode="Markdown")
    elif data == "ef_contact_ph":
        await query.edit_message_text("📱 **Developer Phone:**\n\n+251935008069", parse_mode="Markdown")


# ----------------- SUPPORT -----------------
async def support_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "🤝 **Thanks for using YPSA✨!**\n\n"
        "Your support means a lot. Staying organized and engaged with your studies helps improve the bot, and sharing it with friends helps me keep the servers running!\n\n"
        "How would you like to support?"
    )
    keyboard = [
        [InlineKeyboardButton("⭐ Share the bot", url="https://t.me/share/url?url=https://t.me/b_rey123&text=Check%20out%20this%20awesome%20AI%20study%20bot!")],
        [InlineKeyboardButton("💡 Give feedback", callback_data="ef_feedback_start")],
        [InlineKeyboardButton("❤️ Support / Donate", callback_data="ef_donate_menu")]
    ]
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def donate_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    
    if data == "ef_donate_menu":
        text = "❤️ **Support / Donate**\n\nThank you for wanting to support! Please choose your preferred method:"
        keyboard = [
            [InlineKeyboardButton("📱 Telebirr", callback_data="ef_donate_telebirr")],
            [InlineKeyboardButton("🏦 Commercial Bank of Ethiopia (CBE)", callback_data="ef_donate_cbe")],
            [InlineKeyboardButton("🏦 Awash International Bank (AIB)", callback_data="ef_donate_aib")],
            [InlineKeyboardButton("🏦 Bank of Abyssinia (BOA)", callback_data="ef_donate_boa")],
            [InlineKeyboardButton("« Back", callback_data="ef_support_back")]
        ]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
        
    elif data.startswith("ef_donate_") and data != "ef_donate_menu":
        method = data.split("_")[2]
        
        # Account details mapping
        accounts = {
            "telebirr": ("Telebirr", "+251935008069"),
            "cbe": ("Commercial Bank of Ethiopia (CBE)", "1000750283784"), 
            "aib": ("Awash International Bank (AIB)", "013201561312100"), 
            "boa": ("Bank of Abyssinia (BOA)", "3228216647"), 
        }
        
        name, number = accounts.get(method, ("Bank", "Unknown"))
        text = f"❤️ **Donate via {name}**\n\nAccount Details:\n`{number}`\n\nThank you so much for your support! 🙏"
        
        keyboard = [[InlineKeyboardButton("« Back to Methods", callback_data="ef_donate_menu")]]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
        
    elif data == "ef_support_back":
        text = (
            "🤝 **Thanks for using YPSA✨!**\n\n"
            "Your support means a lot. Staying organized and engaged with your studies helps improve the bot, and sharing it with friends helps me keep the servers running!\n\n"
            "How would you like to support?"
        )
        keyboard = [
            [InlineKeyboardButton("⭐ Share the bot", url="https://t.me/share/url?url=https://t.me/b_rey123&text=Check%20out%20this%20awesome%20AI%20study%20bot!")],
            [InlineKeyboardButton("💡 Give feedback", callback_data="ef_feedback_start")],
            [InlineKeyboardButton("❤️ Support / Donate", callback_data="ef_donate_menu")]
        ]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

# ----------------- FEEDBACK FSM -----------------
WAIT_FEEDBACK = 20

async def feedback_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("💡 **Give Feedback**\n\nPlease type your message below. It will be sent directly to the developer! (Type /cancel to abort)", parse_mode="Markdown")
    return WAIT_FEEDBACK

async def feedback_receive(update: Update, context: ContextTypes.DEFAULT_TYPE):
    import config
    from telegram.constants import ParseMode
    from telegram.ext import ConversationHandler
    
    user_msg = update.message.text
    chat_id = update.effective_chat.id
    
    state = database.get_user_state(chat_id)
    name = state.get("preferred_name", "Unknown User")
    
    dev_msg = f"📩 **New Feedback!**\n\n**From:** {name} (ID: `{chat_id}`)\n**Message:**\n{user_msg}"
    
    try:
        await context.bot.send_message(chat_id=config.ADMIN_ID, text=dev_msg, parse_mode=ParseMode.MARKDOWN)
        await update.message.reply_text("✅ Your feedback has been sent directly to the developer. Thank you!")
    except Exception as e:
        await update.message.reply_text("⚠️ Sorry, the developer hasn't configured their ADMIN_ID properly yet, so this message couldn't be routed!")
        print(f"Failed to send feedback to Admin: {e}")
        
    return ConversationHandler.END
