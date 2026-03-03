import json
import os
import logging
from datetime import datetime, timedelta
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

logging.basicConfig(level=logging.INFO)
TOKEN = "8798648813:AAH8OMFtxEcIBagabCzR0LsxDK9ZHigU6W8"
DATA_FILE = "timeclock_data.json"

# ── Data helpers ───────────────────────────────────────────────────────────────

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE) as f:
            return json.load(f)
    return []

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)

def get_week_bounds(weeks_ago=0):
    """Return (monday, sunday) for the week offset by weeks_ago."""
    today = datetime.now().date()
    monday = today - timedelta(days=today.weekday()) - timedelta(weeks=weeks_ago)
    sunday = monday + timedelta(days=6)
    return monday, sunday

def fmt_week(monday, sunday):
    return f"Mon {monday.strftime('%-m/%-d/%y')} – Sun {sunday.strftime('%-m/%-d/%y')}"

def entries_for_week(data, monday, sunday):
    result = []
    for e in data:
        d = datetime.fromisoformat(e["date"]).date()
        if monday <= d <= sunday:
            result.append(e)
    return result

# ── Commands ───────────────────────────────────────────────────────────────────

async def hours(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user.first_name or update.effective_user.username or "Unknown"
    args = context.args

    if len(args) < 2:
        await update.message.reply_text(
            "❌ Usage: /hours [number] [job description]\nExample: /hours 3.5 tiling basement"
        )
        return

    try:
        hrs = float(args[0])
    except ValueError:
        await update.message.reply_text("❌ First argument must be a number. Example: /hours 3.5 tiling basement")
        return

    description = " ".join(args[1:])
    entry = {
        "user": user,
        "user_id": update.effective_user.id,
        "hours": hrs,
        "description": description,
        "date": datetime.now().isoformat()
    }

    data = load_data()
    data.append(entry)
    save_data(data)

    await update.message.reply_text(f"✅ Logged {hrs} hrs for {user} — {description}")


async def list_hours(update: Update, context: ContextTypes.DEFAULT_TYPE):
    weeks_ago = 0
    if context.args:
        try:
            weeks_ago = int(context.args[0]) - 1
        except ValueError:
            await update.message.reply_text("❌ Usage: /list or /list 2 (for last week)")
            return

    monday, sunday = get_week_bounds(weeks_ago)
    data = load_data()
    entries = entries_for_week(data, monday, sunday)

    if not entries:
        await update.message.reply_text(f"📋 No entries for {fmt_week(monday, sunday)}")
        return

    # Group by user
    by_user = {}
    for e in entries:
        by_user.setdefault(e["user"], []).append(e)

    lines = [f"📋 Week of {fmt_week(monday, sunday)}\n"]

    for user, user_entries in by_user.items():
        total = sum(e["hours"] for e in user_entries)
        lines.append(f"*{user}*")
        for e in user_entries:
            lines.append(f"{e['hours']} — {e['description']}")
        lines.append(f"Total: {total} hrs")
        lines.append("─────────────")

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def total(update: Update, context: ContextTypes.DEFAULT_TYPE):
    weeks_ago = 0
    if context.args:
        try:
            weeks_ago = int(context.args[0]) - 1
        except ValueError:
            await update.message.reply_text("❌ Usage: /total or /total 2 (for last week)")
            return

    monday, sunday = get_week_bounds(weeks_ago)
    data = load_data()
    entries = entries_for_week(data, monday, sunday)

    if not entries:
        await update.message.reply_text(f"⏱ No entries for {fmt_week(monday, sunday)}")
        return

    by_user = {}
    for e in entries:
        by_user.setdefault(e["user"], 0)
        by_user[e["user"]] += e["hours"]

    combined = sum(by_user.values())
    lines = [f"⏱ Week of {fmt_week(monday, sunday)}\n"]
    for user, hrs in by_user.items():
        lines.append(f"{user} — {hrs} hrs")
    lines.append("─────────────")
    lines.append(f"*Combined: {combined} hrs*")

    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "🕐 *TimeClock Commands*\n\n"
        "/hours [number] [description]\n"
        "  Log your hours\n"
        "  _Example: /hours 3.5 tiling basement_\n\n"
        "/list\n"
        "  Show this week's entries for everyone\n"
        "  _/list 2 for last week_\n\n"
        "/total\n"
        "  Show total hours per person this week\n"
        "  _/total 2 for last week_\n\n"
        "/help\n"
        "  Show this message\n\n"
        "_Week runs Monday – Sunday_"
    )
    await update.message.reply_text(text, parse_mode="Markdown")


# ── Main ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("hours", hours))
    app.add_handler(CommandHandler("list", list_hours))
    app.add_handler(CommandHandler("total", total))
    app.add_handler(CommandHandler("help", help_cmd))
    print("TimeClock bot is running...")
    app.run_polling()
