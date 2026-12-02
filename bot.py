import asyncio
import logging
import aiohttp
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    KeyboardButton,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

from config import (
    BOT_TOKEN,
    API_ENDPOINT,
    USER_UID,
    API_KEY,
    REGIONS,
    DEFAULT_REGION,
    LIKE_CHOICES,
)
from storage import add_history_record, get_user_history, get_user_stats

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    keyboard = [
        [KeyboardButton("➕ Add New Likes"), KeyboardButton("📜 History")],
        [KeyboardButton("🌐 Change Region")],
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


def region_inline_keyboard() -> InlineKeyboardMarkup:
    rows = []
    row = []
    for reg in REGIONS:
        row.append(InlineKeyboardButton(reg, callback_data=f"reg:{reg}"))
        if len(row) == 3:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return InlineKeyboardMarkup(rows)


def like_choice_inline_keyboard() -> InlineKeyboardMarkup:
    # 1 -> 10 Likes, 2 -> 20 Likes ...
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("1 • 10 Likes", callback_data="pick:1"),
                InlineKeyboardButton("2 • 20 Likes", callback_data="pick:2"),
            ],
            [
                InlineKeyboardButton("3 • 30 Likes", callback_data="pick:3"),
                InlineKeyboardButton("4 • 50 Likes", callback_data="pick:4"),
            ],
            [
                InlineKeyboardButton("5 • 100 Likes", callback_data="pick:5"),
            ],
        ]
    )


def format_like_options_text(ff_uid: str, region: str) -> str:
    return (
        f"🎯 **UID:** `{ff_uid}` | **Region:** `{region}`\n\n"
        f"কতগুলো লাইক লাগবে সিলেক্ট করুন (বা নম্বর `1`-`5` পাঠান):\n"
        f"`1` — 10 Likes\n"
        f"`2` — 20 Likes\n"
        f"`3` — 30 Likes\n"
        f"`4` — 50 Likes\n"
        f"`5` — 100 Likes"
    )


async def call_like_api(ff_uid: str, region: str) -> tuple[bool, str, int | None]:
    params = {
        "useruid": USER_UID,
        "api": API_KEY,
        "region": region,
        "ff_uid": ff_uid,
    }
    try:
        timeout = aiohttp.ClientTimeout(total=25)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(API_ENDPOINT, params=params) as resp:
                raw_text = await resp.text()
                try:
                    data = await resp.json(content_type=None)
                except Exception:
                    data = None

                if isinstance(data, dict):
                    is_ok = resp.status == 200 and (
                        data.get("status") is True
                        or str(data.get("status", "")).lower() == "success"
                        or data.get("success") is True
                        or data.get("code") == 200
                        or "success" in str(data.get("message", "")).lower()
                        or data.get("LikesGivenByAPI") is not None
                        or data.get("likes_added") is not None
                    )

                    actual = (
                        data.get("LikesGivenByAPI")
                        or data.get("likes_added")
                        or data.get("added_likes")
                    )
                    try:
                        actual_int = int(actual) if actual is not None else None
                    except (ValueError, TypeError):
                        actual_int = None

                    player = data.get("PlayerNickname") or data.get("nickname") or ""
                    msg = data.get("message") or data.get("msg") or ""
                    parts = []
                    if player:
                        parts.append(f"Player: {player}")
                    if msg:
                        parts.append(str(msg))
                    note = " | ".join(parts) if parts else ("Likes delivered" if is_ok else "API did not confirm success")
                    return is_ok, note[:140], actual_int

                if resp.status == 200 and raw_text.strip():
                    return True, raw_text.strip()[:120], None
                return False, f"HTTP {resp.status}: {raw_text.strip()[:100] or 'Empty response'}", None

    except asyncio.TimeoutError:
        return False, "Server timeout — আবার চেষ্টা করুন", None
    except Exception as e:
        logger.exception("API request error: %s", e)
        return False, "Connection error — সার্ভারের সাথে সংযোগ হয়নি", None


async def execute_like_request(
    bot,
    chat_id: int,
    status_msg_id: int,
    ff_uid: str,
    region: str,
    choice_key: str,
) -> None:
    requested_likes = LIKE_CHOICES[choice_key]

    await bot.edit_message_text(
        chat_id=chat_id,
        message_id=status_msg_id,
        text=(
            f"⏳ **Processing...**\n\n"
            f"• **UID:** `{ff_uid}`\n"
            f"• **Region:** `{region}`\n"
            f"• **Selected:** `{choice_key}` ({requested_likes} Likes)\n\n"
            f"লাইক পাঠানো হচ্ছে, অনুগ্রহ করে অপেক্ষা করুন..."
        ),
        parse_mode="Markdown",
    )

    is_success, note, actual_likes = await call_like_api(ff_uid, region)
    final_likes = actual_likes if (is_success and actual_likes is not None) else requested_likes

    add_history_record(
        chat_id=chat_id,
        ff_uid=ff_uid,
        region=region,
        requested_likes=requested_likes,
        status="Success" if is_success else "Failed",
        note=note,
        actual_likes=actual_likes if is_success else 0,
    )

    if is_success:
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=status_msg_id,
            text=(
                f"✅ **Success!**\n\n"
                f"• **UID:** `{ff_uid}`\n"
                f"• **Region:** `{region}`\n"
                f"• **Likes:** `+{final_likes}`\n"
                f"• **Info:** {note}"
            ),
            parse_mode="Markdown",
        )
    else:
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=status_msg_id,
            text=(
                f"❌ **Failed!**\n\n"
                f"• **UID:** `{ff_uid}`\n"
                f"• **Region:** `{region}`\n"
                f"• **Requested:** `{requested_likes}` Likes\n"
                f"• **Reason:** {note}"
            ),
            parse_mode="Markdown",
        )


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.setdefault("region", DEFAULT_REGION)
    context.user_data["step"] = "awaiting_uid"
    context.user_data.pop("pending_uid", None)

    region = context.user_data["region"]
    await update.message.reply_text(
        f"⚡ **Free Fire Auto Like Bot**\n\n"
        f"বর্তমান Region: `{region}`\n"
        f"নিচের বাটন থেকে **➕ Add New Likes** চাপুন অথবা সরাসরি **Free Fire UID** পাঠান।",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )


async def send_history(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    records = get_user_history(chat_id, limit=10)
    total_orders, total_likes = get_user_stats(chat_id)

    if not records:
        await update.message.reply_text(
            "📜 **Order History**\n\nএখনো কোনো লাইক হিস্ট্রি নেই। **➕ Add New Likes** দিয়ে শুরু করুন।",
            parse_mode="Markdown",
            reply_markup=main_menu_keyboard(),
        )
        return

    lines = [
        f"📜 **Order History** (শেষ {len(records)}টি)",
        f"📊 মোট অর্ডার: `{total_orders}` | মোট সাকসেস লাইক: `+{total_likes}`\n",
    ]
    for idx, item in enumerate(records, start=1):
        icon = "✅" if item.get("status") == "Success" else "❌"
        lines.append(
            f"{idx}. {icon} **UID:** `{item['ff_uid']}` ({item['region']}) — "
            f"**+{item['actual_likes']} Likes** | *{item['status']}*\n"
            f"   🕒 {item['time']}"
        )

    await update.message.reply_text(
        "\n".join(lines),
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    data = query.data or ""

    if data.startswith("reg:"):
        chosen_reg = data.split(":", 1)[1]
        context.user_data["region"] = chosen_reg
        context.user_data["step"] = "awaiting_uid"
        await query.edit_message_text(
            f"🌐 Region সেট করা হয়েছে: **`{chosen_reg}`**\n\nএখন তোমার **Free Fire UID** পাঠাও:",
            parse_mode="Markdown",
        )
        return

    if data.startswith("pick:"):
        choice_key = data.split(":", 1)[1]
        pending_uid = context.user_data.get("pending_uid")
        region = context.user_data.get("region", DEFAULT_REGION)

        if choice_key not in LIKE_CHOICES or not pending_uid:
            await query.edit_message_text("⚠️ সেশন পাওয়া যায়নি। নতুন করে UID পাঠাও।")
            context.user_data["step"] = "awaiting_uid"
            return

        context.user_data["step"] = "awaiting_uid"
        context.user_data.pop("pending_uid", None)

        await execute_like_request(
            bot=context.bot,
            chat_id=query.message.chat_id,
            status_msg_id=query.message.message_id,
            ff_uid=pending_uid,
            region=region,
            choice_key=choice_key,
        )


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (update.message.text or "").strip()
    context.user_data.setdefault("region", DEFAULT_REGION)

    if text == "➕ Add New Likes":
        context.user_data["step"] = "awaiting_uid"
        context.user_data.pop("pending_uid", None)
        await update.message.reply_text(
            f"🎯 **Add New Likes** (Region: `{context.user_data['region']}`)\n\n"
            f"তোমার **Free Fire UID** লিখে পাঠাও:",
            parse_mode="Markdown",
            reply_markup=main_menu_keyboard(),
        )
        return

    if text == "📜 History":
        await send_history(update, context)
        return

    if text == "🌐 Change Region":
        await update.message.reply_text(
            "🌐 তোমার সার্ভার **Region** সিলেক্ট করো:",
            parse_mode="Markdown",
            reply_markup=region_inline_keyboard(),
        )
        return

    step = context.user_data.get("step", "awaiting_uid")

    # ইউজার যদি অপশন সিলেক্ট করার ধাপে থাকে এবং 1-5 এর যেকোনো একটি নম্বর দেয়
    if step == "awaiting_choice" and text in LIKE_CHOICES:
        pending_uid = context.user_data.get("pending_uid")
        region = context.user_data.get("region", DEFAULT_REGION)

        if not pending_uid:
            context.user_data["step"] = "awaiting_uid"
            await update.message.reply_text("আগে Free Fire UID পাঠাও।")
            return

        context.user_data["step"] = "awaiting_uid"
        context.user_data.pop("pending_uid", None)

        status_msg = await update.message.reply_text(
            "⏳ **Processing...**",
            parse_mode="Markdown",
        )
        await execute_like_request(
            bot=context.bot,
            chat_id=update.effective_chat.id,
            status_msg_id=status_msg.message_id,
            ff_uid=pending_uid,
            region=region,
            choice_key=text,
        )
        return

    # অন্যথায় ইনপুটকে Free Fire UID হিসেবে ধরবে
    clean_uid = "".join(ch for ch in text if ch.isdigit())
    if len(clean_uid) < 5:
        await update.message.reply_text(
            "⚠️ সঠিক **Free Fire UID** (শুধু সংখ্যা) পাঠাও, অথবা নিচের বাটন ব্যবহার করো।",
            reply_markup=main_menu_keyboard(),
        )
        return

    region = context.user_data.get("region", DEFAULT_REGION)
    context.user_data["pending_uid"] = clean_uid
    context.user_data["step"] = "awaiting_choice"

    await update.message.reply_text(
        format_like_options_text(clean_uid, region),
        parse_mode="Markdown",
        reply_markup=like_choice_inline_keyboard(),
    )


def main() -> None:
    if BOT_TOKEN == "YOUR_TELEGRAM_BOT_TOKEN_HERE":
        raise RuntimeError("config.py ফাইলে তোমার আসল BOT_TOKEN বসাও।")

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    print("Bot is running...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
