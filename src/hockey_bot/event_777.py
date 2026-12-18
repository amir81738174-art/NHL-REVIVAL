import os
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

EVENT_CARD_ID = "event-777-datsyuk-01"
EVENT_KEY = "event_777"
CB_STATUS = "ev777:status"
CB_CLAIM = "ev777:claim"


def get_target_matches() -> int:
    raw = os.getenv("EVENT_777_TARGET", "777").strip()
    try:
        return max(1, int(raw))
    except ValueError:
        return 777


def menu_button(matches: int, claimed: bool) -> InlineKeyboardButton:
    target = get_target_matches()
    if claimed:
        text = f"777 (IceDynasty): получено"
    else:
        text = f"777 (IceDynasty): {matches}/{target}"
    return InlineKeyboardButton(text=text, callback_data=CB_STATUS)


def event_keyboard(matches: int, claimed: bool) -> InlineKeyboardMarkup:
    target = get_target_matches()
    rows = []
    if not claimed and matches >= target:
        rows.append([InlineKeyboardButton("Забрать Павла Дацюка", callback_data=CB_CLAIM)])
    rows.append([InlineKeyboardButton("Назад в меню", callback_data="menu:main")])
    return InlineKeyboardMarkup(rows)


async def handle_event_callback(update, context, db_repo, economy_repo) -> None:
    query = update.callback_query
    user_id = query.from_user.id
    target = get_target_matches()

    matches = await db_repo.get_completed_matches(user_id)
    claimed = await db_repo.is_event_claimed(user_id, EVENT_KEY)

    if query.data == CB_STATUS:
        if claimed:
            status = "Награда уже получена."
        elif matches >= target:
            status = "Цель выполнена — можно забирать карту!"
        else:
            status = f"Осталось матчей: {target - matches}"

        text = (
            f"Ивент «{target} матчей» — IceDynasty\n"
            f"Награда: Павел Дацюк ({EVENT_CARD_ID})\n"
            f"Сыграно: {matches} / {target}\n"
            f"{status}"
        )
        await query.edit_message_text(text, reply_markup=event_keyboard(matches, claimed))
        return

    if query.data == CB_CLAIM:
        if claimed:
            await query.answer("Ты уже забрал эту карту.", show_alert=True)
            return
        if matches < target:
            await query.answer(f"Нужно сыграть {target} матчей.", show_alert=True)
            return

        ok = await db_repo.try_claim_event(user_id, EVENT_KEY)
        if not ok:
            await query.answer("Карта уже выдана.", show_alert=True)
            return

        await economy_repo.grant_card(user_id, EVENT_CARD_ID)
        await query.edit_message_text(
            f"Поздравляю! Карта Павла Дацюка ({EVENT_CARD_ID}) добавлена в клуб IceDynasty.",
            reply_markup=event_keyboard(matches, True),
        )
