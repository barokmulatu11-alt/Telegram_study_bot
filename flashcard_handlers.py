import ai
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from database import get_user_state
from pdf_utils import fetch_and_parse_pdf

async def start_fc_setup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    keyboard = [
        [InlineKeyboardButton("5", callback_data="fcset_5"),
         InlineKeyboardButton("10", callback_data="fcset_10"),
         InlineKeyboardButton("15", callback_data="fcset_15")],
        [InlineKeyboardButton("20", callback_data="fcset_20"),
         InlineKeyboardButton("25", callback_data="fcset_25")],
        [InlineKeyboardButton("« Back to Menu", callback_data="study_back")]
    ]
    await query.edit_message_text("🗂️ **Flashcard Setup**\n\nHow many flashcards do you want to generate for this session?", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def handle_fc_setup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    
    if data.startswith("fcset_"):
        num = int(data.split("_")[1])
        chat_id = update.effective_chat.id
        
        user_state = get_user_state(chat_id)
        
        await query.edit_message_text(f"⏳ Generating {num} Flashcards... This may take up to 15 seconds. (Fetching cloud file...)")
        pdf_text = await fetch_and_parse_pdf(chat_id, user_state['subject'], user_state['unit'], context.bot)
        
        if not pdf_text:
            await query.edit_message_text("❌ Cloud fetch failed. File may be corrupted.")
            return
            
        fc_data = ai.generate_flashcards(pdf_text, num_cards=num)
        
        if not fc_data:
            await query.edit_message_text("❌ Failed to generate Flashcards. The AI might not have understood the document. Try reducing the count.")
            return
            
        context.user_data['fc_session'] = {
            'cards': fc_data,
            'index': 0,
            'total': len(fc_data),
            'known': 0
        }
        
        await _render_fc_side(update, context, side="front")

async def _render_fc_side(update: Update, context: ContextTypes.DEFAULT_TYPE, side="front"):
    query = update.callback_query
    session = context.user_data.get('fc_session', None)
    
    if not session or session['index'] >= session['total']:
        return await render_fc_summary(update, context)
        
    idx = session['index']
    card = session['cards'][idx]
    
    if side == "front":
        text = f"🗂️ **Card {idx + 1} of {session['total']}**\n\n**Front:**\n{card['front']}"
        keyboard = [
            [InlineKeyboardButton("👀 Show Answer", callback_data="fcctrl_flip")],
            [InlineKeyboardButton("❌ End Session", callback_data="fcctrl_end")]
        ]
    else:
        text = f"🗂️ **Card {idx + 1} of {session['total']}**\n\n**Front:**\n{card['front']}\n\n**Back:**\n{card['back']}\n\n*Did you know this?*"
        keyboard = [
            [InlineKeyboardButton("👍 I knew this", callback_data="fcctrl_knew"),
             InlineKeyboardButton("👎 I didn't know this", callback_data="fcctrl_didnt")],
            [InlineKeyboardButton("⬅️ Previous", callback_data="fcctrl_prev"),
             InlineKeyboardButton("❌ End Session", callback_data="fcctrl_end")]
        ]
        
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def handle_fc_control(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    session = context.user_data.get('fc_session', None)
    
    if not session:
        return
        
    if data == "fcctrl_flip":
        await _render_fc_side(update, context, side="back")
    elif data == "fcctrl_knew":
        session['known'] += 1
        session['index'] += 1
        await _render_fc_side(update, context, side="front")
    elif data == "fcctrl_didnt":
        session['index'] += 1
        await _render_fc_side(update, context, side="front")
    elif data == "fcctrl_prev":
        if session['index'] > 0:
            session['index'] -= 1
        await _render_fc_side(update, context, side="front")
    elif data == "fcctrl_end":
        await render_fc_summary(update, context)

async def render_fc_summary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    session = context.user_data.get('fc_session', None)
    if not session:
        return
        
    total_seen = session['index']
    if total_seen == 0: total_seen = 1
    
    text = (
        f"🏁 **Flashcard Session Complete!**\n\n"
        f"Cards Reviewed: {total_seen}\n"
        f"Cards Known: {session['known']}\n\n"
        f"Awesome job reinforcing your memory! 🧠"
    )
    
    context.user_data['fc_session'] = None
    keyboard = [[InlineKeyboardButton("« Back to Menu", callback_data="study_back")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
