import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)
from database import (
    get_user_subjects, get_user_state, add_schedule, get_recent_schedules,
    get_today_schedules, delete_schedule, update_schedule_status, get_schedule_by_id, update_user_state, get_active_schedules
)

# States
(
    WAIT_SCHED_SUBJECT, 
    WAIT_SCHED_TOPIC, 
    WAIT_SCHED_DATE, 
    WAIT_SCHED_TIME, 
    WAIT_SCHED_DURATION, 
    WAIT_SCHED_CONFIRM
) = range(6)

async def schedule_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = "📅 **Your Study Planner**\n\nWhat would you like to do?"
    keyboard = [
        [InlineKeyboardButton("➕ Add Session", callback_data="sched_add")],
        [InlineKeyboardButton("📋 View Schedule", callback_data="sched_view")],
        [InlineKeyboardButton("❌ Delete Session", callback_data="sched_del_list")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    if update.message:
        await update.message.reply_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    else:
        await update.callback_query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")
    return ConversationHandler.END

# ----------------- ADD SESSION FLOW -----------------
async def sched_add_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    chat_id = update.effective_chat.id
    context.user_data['sched_data'] = {}
    
    subjects = get_user_subjects(chat_id)
    keyboard = []
    if subjects:
        for s in subjects:
            keyboard.append([InlineKeyboardButton(s, callback_data=f"ssub_{s}")])
    keyboard.append([InlineKeyboardButton("❌ Cancel", callback_data="sched_cancel")])
    
    await query.edit_message_text("What subject do you want to study?\n(Type a new one or select from below)", reply_markup=InlineKeyboardMarkup(keyboard))
    return WAIT_SCHED_SUBJECT

async def sched_receive_subject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message:
        subject = update.message.text
        context.user_data['sched_data']['subject'] = subject
        await update.message.reply_text("What topic or unit?")
    else:
        query = update.callback_query
        await query.answer()
        subject = query.data.split("ssub_")[1]
        context.user_data['sched_data']['subject'] = subject
        await query.edit_message_text(f"Selected: {subject}\n\nWhat topic or unit?")
    return WAIT_SCHED_TOPIC

async def sched_receive_topic(update: Update, context: ContextTypes.DEFAULT_TYPE):
    topic = update.message.text
    context.user_data['sched_data']['topic'] = topic
    
    keyboard = [
        [InlineKeyboardButton("Today", callback_data="sdate_today"), InlineKeyboardButton("Tomorrow", callback_data="sdate_tomorrow")],
        [InlineKeyboardButton("❌ Cancel", callback_data="sched_cancel")]
    ]
    await update.message.reply_text("When? (Select or type YYYY-MM-DD)", reply_markup=InlineKeyboardMarkup(keyboard))
    return WAIT_SCHED_DATE
    
async def sched_receive_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message:
        date_str = update.message.text
        # Basic validation could go here
    else:
        query = update.callback_query
        await query.answer()
        choice = query.data.split("sdate_")[1]
        now = datetime.datetime.now()
        if choice == "today":
            date_str = now.strftime("%Y-%m-%d")
        else:
            date_str = (now + datetime.timedelta(days=1)).strftime("%Y-%m-%d")
            
    context.user_data['sched_data']['date'] = date_str
    
    msg = "What time? (e.g., 14:30 or 02:00 PM)"
    if update.message:
        await update.message.reply_text(msg)
    else:
        await query.edit_message_text(msg)
    return WAIT_SCHED_TIME

async def sched_receive_time(update: Update, context: ContextTypes.DEFAULT_TYPE):
    time_str = update.message.text
    # Assume validation passes for now
    
    # Try parsing
    try:
        parsed_time = datetime.datetime.strptime(time_str, "%H:%M")
        time_str = parsed_time.strftime("%H:%M")
    except ValueError:
        try:
            parsed_time = datetime.datetime.strptime(time_str, "%I:%M %p")
            time_str = parsed_time.strftime("%H:%M")
        except ValueError:
            await update.message.reply_text("❌ Invalid format. Use HH:MM (e.g. 14:30). Try again:")
            return WAIT_SCHED_TIME
            
    context.user_data['sched_data']['time'] = time_str
    
    keyboard = [
        [InlineKeyboardButton("30 min", callback_data="sdur_30"), InlineKeyboardButton("1 hour", callback_data="sdur_60")],
        [InlineKeyboardButton("2 hours", callback_data="sdur_120")]
    ]
    await update.message.reply_text("How long?", reply_markup=InlineKeyboardMarkup(keyboard))
    return WAIT_SCHED_DURATION

async def sched_receive_duration(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data == "sched_cancel": return await sched_cancel(update, context)
        
    dur = int(query.data.split("sdur_")[1])
    context.user_data['sched_data']['duration'] = dur
    
    # Need reminder?
    keyboard = [
        [InlineKeyboardButton("10 min before", callback_data="srem_10"), InlineKeyboardButton("30 min before", callback_data="srem_30")],
        [InlineKeyboardButton("1 hr before", callback_data="srem_60"), InlineKeyboardButton("No reminder", callback_data="srem_0")],
        [InlineKeyboardButton("❌ Cancel", callback_data="sched_cancel")]
    ]
    await query.edit_message_text("Set a reminder?", reply_markup=InlineKeyboardMarkup(keyboard))
    return WAIT_SCHED_CONFIRM

async def sched_receive_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data == "sched_cancel": return await sched_cancel(update, context)
    
    if "srem_" in query.data:
        rem = int(query.data.split("srem_")[1])
        context.user_data['sched_data']['reminder'] = rem
    else:
        rem = context.user_data['sched_data'].get('reminder', 0)
        
    data = context.user_data.get('sched_data', {})
    
    if "sconf_" in query.data:
        return await sched_save(update, context)
        
    summary = (
        f"📘 **{data['subject']}** - {data['topic']}\n"
        f"📅 {data['date']}\n"
        f"⏰ {data['time']}\n"
        f"⏳ {data['duration']} min\n"
        f"🔔 Reminder: {rem} min before"
    )
    
    keyboard = [
        [InlineKeyboardButton("✅ Confirm", callback_data="sconf_yes"), InlineKeyboardButton("❌ Cancel", callback_data="sched_cancel")]
    ]
    await query.edit_message_text(f"Please confirm your session:\n\n{summary}", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    return WAIT_SCHED_CONFIRM

async def sched_save(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
        
    data = context.user_data.get('sched_data')
    if data:
        chat_id = update.effective_chat.id
        s_id = add_schedule(chat_id, data['subject'], data['topic'], data['date'], data['time'], data['duration'], data['reminder'])
        
        # Schedule the job!
        schedule_datetime_str = f"{data['date']} {data['time']}"
        session_dt = datetime.datetime.strptime(schedule_datetime_str, "%Y-%m-%d %H:%M")
        now = datetime.datetime.now()
        
        # Reminder
        if data['reminder'] > 0:
            rem_dt = session_dt - datetime.timedelta(minutes=data['reminder'])
            if rem_dt > now:
                delay = (rem_dt - now).total_seconds()
                context.job_queue.run_once(send_reminder, delay, data=s_id, name=f"rem_{s_id}")
        
        # Completion tracking (schedule it for end of session)
        end_dt = session_dt + datetime.timedelta(minutes=data['duration'])
        if end_dt > now:
            delay = (end_dt - now).total_seconds()
            context.job_queue.run_once(ask_completion, delay, data=s_id, name=f"comp_{s_id}")
            
    await query.edit_message_text("✅ Session saved! Returning to planner...")
    # call schedule_menu but from the context of a new message to prevent edit error
    await context.bot.send_message(chat_id=chat_id, text="📅 **Your Study Planner**\n\nWhat would you like to do?", reply_markup=InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Add Session", callback_data="sched_add")],
        [InlineKeyboardButton("📋 View Schedule", callback_data="sched_view")],
        [InlineKeyboardButton("❌ Delete Session", callback_data="sched_del_list")]
    ]), parse_mode="Markdown")
    return ConversationHandler.END

async def sched_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("❌ Cancelled scheduler.")
    await schedule_menu(update, context)
    return ConversationHandler.END

# ----------------- VIEW/DELETE HANDLERS -----------------

async def sched_view(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    chat_id = update.effective_chat.id
    
    schedules = get_recent_schedules(chat_id, 10)
    
    if not schedules:
        await query.edit_message_text("You have no scheduled sessions.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("« Back", callback_data="sched_menu")]]))
        return
        
    text = "📅 **Your Upcoming Sessions**\n\n"
    # Group by date ideally, but simple list for now
    for s in schedules:
        icon = "✅" if s['status'] == 'completed' else "⏳"
        text += f"{icon} **{s['date']}** at {s['time']}\n  {s['subject']} ({s['topic']})\n"
        
    keyboard = [[InlineKeyboardButton("« Back", callback_data="sched_menu")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def sched_del_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    chat_id = update.effective_chat.id
    
    schedules = get_recent_schedules(chat_id, 10)
    
    if not schedules:
        await query.edit_message_text("You have no sessions to delete.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("« Back", callback_data="sched_menu")]]))
        return
        
    keyboard = []
    for s in schedules:
        if s['status'] == 'pending':
            desc = f"{s['date']} {s['time']} - {s['subject'][:10]}"
            keyboard.append([InlineKeyboardButton(f"❌ {desc}", callback_data=f"sdel_{s['id']}")])
            
    keyboard.append([InlineKeyboardButton("« Back", callback_data="sched_menu")])
    await query.edit_message_text("Select a session to delete:", reply_markup=InlineKeyboardMarkup(keyboard))
    
async def sched_delete_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    s_id = query.data.split("sdel_")[1]
    
    delete_schedule(int(s_id))
    
    # Also cancel any pending jobs
    current_jobs = context.job_queue.get_jobs_by_name(f"rem_{s_id}")
    for job in current_jobs:
        job.schedule_removal()
    
    current_jobs = context.job_queue.get_jobs_by_name(f"comp_{s_id}")
    for job in current_jobs:
        job.schedule_removal()
        
    await query.edit_message_text("✅ Session deleted.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("« Back", callback_data="sched_menu")]]))

# ----------------- JOBS & UTILS -----------------

async def send_reminder(context: ContextTypes.DEFAULT_TYPE):
    job = context.job
    s_id = job.data
    sched = get_schedule_by_id(s_id)
    if not sched or sched['status'] != 'pending': return
    
    msg = f"⏰ **Reminder!**\n\nYou have {sched['subject']} ({sched['topic']}) in {sched['reminder_mins']} minutes!"
    keyboard = [[InlineKeyboardButton("▶️ Start Studying", callback_data=f"startnow_{s_id}")]]
    await context.bot.send_message(chat_id=sched['chat_id'], text=msg, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def ask_completion(context: ContextTypes.DEFAULT_TYPE):
    job = context.job
    s_id = job.data
    sched = get_schedule_by_id(s_id)
    if not sched or sched['status'] != 'pending': return
    
    msg = f"Hey! Your scheduled session for {sched['subject']} ({sched['topic']}) has ended.\n\nDid you complete it?"
    keyboard = [
        [InlineKeyboardButton("✅ Yes", callback_data=f"scomp_yes_{s_id}"), InlineKeyboardButton("❌ No", callback_data=f"scomp_no_{s_id}")]
    ]
    await context.bot.send_message(chat_id=sched['chat_id'], text=msg, reply_markup=InlineKeyboardMarkup(keyboard))
    
async def handle_completion(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    status_flag = "completed" if "yes" in query.data else "missed"
    s_id = query.data.split("_")[-1]
    
    update_schedule_status(int(s_id), status_flag)
    
    text = "Great job! Keep it up! 🌟" if status_flag == "completed" else "No worries, try to catch up later! 💪"
    await query.edit_message_text(text)

async def handle_start_now(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    s_id = query.data.split("_")[-1]
    
    sched = get_schedule_by_id(s_id)
    if sched:
        update_user_state(sched['chat_id'], subject=sched['subject'], unit=sched['topic'])
        # Call the study menu dynamically
        from handlers import study_menu
        
        # We need an update object with a message attached in study_menu logic
        # For simplicity, send a new message
        await context.bot.send_message(chat_id=sched['chat_id'], text="✅ Subject switched. Ready to study!")
        await study_menu(update, context)

# ----------------- TODAY OVERVIEW -----------------
async def today_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    schedules = get_today_schedules(chat_id, today)
    
    if not schedules:
        await update.message.reply_text("You have no sessions scheduled for today.\n\nStart planning with `/schedule`")
        return
        
    text = "📅 **Today's Study Plan**\n\n"
    completed = 0
    for s in schedules:
        icon = "⏳"
        if s['status'] == 'completed':
            icon = "✅"
            completed += 1
        elif s['status'] == 'missed':
            icon = "❌"
        text += f"{icon} **{s['time']}** - {s['subject']} ({s['duration']} min)\n"
        
    text += f"\n**Progress:** {completed}/{len(schedules)} completed"
    await update.message.reply_text(text, parse_mode="Markdown")

def load_schedule_jobs(app):
    schedules = get_active_schedules()
    now = datetime.datetime.now()
    for s in schedules:
        schedule_datetime_str = f"{s['date']} {s['time']}"
        try:
            session_dt = datetime.datetime.strptime(schedule_datetime_str, "%Y-%m-%d %H:%M")
            # Reminder
            if s['reminder_mins'] > 0:
                rem_dt = session_dt - datetime.timedelta(minutes=s['reminder_mins'])
                if rem_dt > now:
                    delay = (rem_dt - now).total_seconds()
                    app.job_queue.run_once(send_reminder, delay, data=s['id'], name=f"rem_{s['id']}")
                    
            # Completion tracking
            end_dt = session_dt + datetime.timedelta(minutes=s['duration'])
            if end_dt > now:
                delay = (end_dt - now).total_seconds()
                app.job_queue.run_once(ask_completion, delay, data=s['id'], name=f"comp_{s['id']}")
        except Exception as e:
            print(f"Failed to load job {s['id']}: {e}")

