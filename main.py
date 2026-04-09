from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    filters,
)
from config import TOKEN
import handlers
import quiz_handlers
import flashcard_handlers
import schedule_handlers
import extra_handlers

def main():
    print("Initializing YPSA✨...")
    
    app = (
        ApplicationBuilder()
        .token(TOKEN)
        .connect_timeout(30.0)
        .read_timeout(30.0)
        .build()
    )

    # Basic Commands
    # Onboarding Flow
    onboarding_conv = ConversationHandler(
        entry_points=[CommandHandler("start", handlers.start)],
        states={
            handlers.WAIT_ONBOARDING_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.receive_name)]
        },
        fallbacks=[CommandHandler("cancel", handlers.cancel)],
        per_message=False
    )
    app.add_handler(onboarding_conv)

    # Setname Flow
    setname_conv = ConversationHandler(
        entry_points=[CommandHandler("setname", handlers.setname_start)],
        states={
            handlers.WAIT_SETNAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.setname_receive)]
        },
        fallbacks=[CommandHandler("cancel", handlers.cancel)],
        per_message=False
    )
    app.add_handler(setname_conv)
    
    # Feedback Flow
    feedback_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(extra_handlers.feedback_start, pattern="^ef_feedback_start$")],
        states={
            extra_handlers.WAIT_FEEDBACK: [MessageHandler(filters.TEXT & ~filters.COMMAND, extra_handlers.feedback_receive)]
        },
        fallbacks=[CommandHandler("cancel", handlers.cancel)],
        per_message=False
    )
    app.add_handler(feedback_conv)
    app.add_handler(CommandHandler("help", handlers.help_command))
    app.add_handler(CommandHandler("study", handlers.study_menu))
    app.add_handler(CommandHandler("myfiles", handlers.myfiles_command))
    app.add_handler(CommandHandler("ask", handlers.ask_anything))
    app.add_handler(CommandHandler("schedule", schedule_handlers.schedule_menu))
    app.add_handler(CommandHandler("today", schedule_handlers.today_command))
    app.add_handler(CommandHandler("done", handlers.done_studying))

    # Extra Engagement Commands
    app.add_handler(CommandHandler("fun_fact", extra_handlers.fun_fact_command))
    app.add_handler(CommandHandler("forget", extra_handlers.forget_command))
    app.add_handler(CommandHandler("contact", extra_handlers.contact_command))
    app.add_handler(CommandHandler("support", extra_handlers.support_command))

    # Conversation Handler for File Upload Flow
    upload_conv = ConversationHandler(
        entry_points=[
            CommandHandler("upload", handlers.upload_start),
            CallbackQueryHandler(handlers.upload_start_button, pattern="^start_upload$")
        ],
        states={
            handlers.WAIT_PDF: [MessageHandler(filters.Document.ALL, handlers.receive_pdf)],
            handlers.WAIT_SUBJECT: [MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.receive_subject)],
            handlers.WAIT_UNIT: [MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.receive_unit)],
        },
        fallbacks=[
            CommandHandler("cancel", handlers.cancel),
            CommandHandler("start", handlers.start),
            CommandHandler("done", handlers.done_studying)
        ],
        per_message=False
    )
    app.add_handler(upload_conv)
    
    # Route Quiz Interactions
    app.add_handler(CallbackQueryHandler(quiz_handlers.start_quiz_setup, pattern="^quiz_start_root$"))
    app.add_handler(CallbackQueryHandler(quiz_handlers.handle_quiz_setup, pattern="^quizset_"))
    app.add_handler(CallbackQueryHandler(quiz_handlers.handle_quiz_answer, pattern="^quizans_"))
    app.add_handler(CallbackQueryHandler(quiz_handlers.handle_quiz_control, pattern="^quizctrl_"))

    # Route Flashcard Interactions
    app.add_handler(CallbackQueryHandler(flashcard_handlers.start_fc_setup, pattern="^fc_start_root$"))
    app.add_handler(CallbackQueryHandler(flashcard_handlers.handle_fc_setup, pattern="^fcset_"))
    app.add_handler(CallbackQueryHandler(flashcard_handlers.handle_fc_control, pattern="^fcctrl_"))

    # Route Schedule Interactions
    sched_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(schedule_handlers.sched_add_start, pattern="^sched_add$")
        ],
        states={
            schedule_handlers.WAIT_SCHED_SUBJECT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, schedule_handlers.sched_receive_subject),
                CallbackQueryHandler(schedule_handlers.sched_receive_subject, pattern="^ssub_")
            ],
            schedule_handlers.WAIT_SCHED_TOPIC: [MessageHandler(filters.TEXT & ~filters.COMMAND, schedule_handlers.sched_receive_topic)],
            schedule_handlers.WAIT_SCHED_DATE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, schedule_handlers.sched_receive_date),
                CallbackQueryHandler(schedule_handlers.sched_receive_date, pattern="^sdate_")
            ],
            schedule_handlers.WAIT_SCHED_TIME: [MessageHandler(filters.TEXT & ~filters.COMMAND, schedule_handlers.sched_receive_time)],
            schedule_handlers.WAIT_SCHED_DURATION: [
                CallbackQueryHandler(schedule_handlers.sched_receive_duration, pattern="^sdur_"),
                CallbackQueryHandler(schedule_handlers.sched_cancel, pattern="^sched_cancel$")
            ],
            schedule_handlers.WAIT_SCHED_CONFIRM: [
                CallbackQueryHandler(schedule_handlers.sched_receive_confirm, pattern="^srem_"),
                CallbackQueryHandler(schedule_handlers.sched_receive_confirm, pattern="^sconf_"),
                CallbackQueryHandler(schedule_handlers.sched_cancel, pattern="^sched_cancel$")
            ]
        },
        fallbacks=[
            CommandHandler("cancel", schedule_handlers.sched_cancel),
            CallbackQueryHandler(schedule_handlers.sched_cancel, pattern="^sched_cancel$")
        ],
        per_message=False
    )
    app.add_handler(sched_conv)

    # Standalone callbacks for schedule menus
    app.add_handler(CallbackQueryHandler(schedule_handlers.schedule_menu, pattern="^sched_menu$"))
    app.add_handler(CallbackQueryHandler(schedule_handlers.sched_view, pattern="^sched_view$"))
    app.add_handler(CallbackQueryHandler(schedule_handlers.sched_del_list, pattern="^sched_del_list$"))
    app.add_handler(CallbackQueryHandler(schedule_handlers.sched_delete_confirm, pattern="^sdel_"))
    app.add_handler(CallbackQueryHandler(schedule_handlers.handle_completion, pattern="^scomp_"))
    app.add_handler(CallbackQueryHandler(schedule_handlers.handle_start_now, pattern="^startnow_"))

    # Extra Commands callbacks
    app.add_handler(CallbackQueryHandler(extra_handlers.fun_fact_callback, pattern="^ef_fact$"))
    app.add_handler(CallbackQueryHandler(extra_handlers.forget_callback, pattern="^ef_forget_"))
    app.add_handler(CallbackQueryHandler(extra_handlers.contact_callback, pattern="^ef_contact_"))
    app.add_handler(CallbackQueryHandler(extra_handlers.donate_callback, pattern="^ef_donate_"))
    app.add_handler(CallbackQueryHandler(extra_handlers.donate_callback, pattern="^ef_support_back$"))

    # Generic Handlers Intercept
    app.add_handler(CallbackQueryHandler(handlers.button_handler))

    print("Initializing database...")
    import database
    database.init_db()

    print("Loading active schedule jobs...")
    schedule_handlers.load_schedule_jobs(app)

    print("YPSA✨ is successfully running! Waiting for messages...")
    app.run_polling()

if __name__ == "__main__":
    main()
