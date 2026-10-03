"""Admin commands. Available only to Telegram ids from ADMIN_IDS."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import UTC, datetime
from html import escape

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.filters import Command, CommandObject
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from sqlalchemy import select

from hockey_bot.bot.callbacks import AdminCb
from hockey_bot.db.models import Broadcast, ErrorLog, Match
from hockey_bot.game import admin
from hockey_bot.game.errors import GameError
from hockey_bot.game.matches import export_for_replay, load_segments
from hockey_bot.sim.engine import replay
from hockey_bot.sim.types import Lineup, Tactic

log = logging.getLogger(__name__)

ADMIN_HELP = (
    "🛠 <b>Админ-команды</b>\n"
    "/user &lt;tg_id|#id&gt; — карточка игрока\n"
    "/find_card &lt;фамилия&gt; — найти id карточки\n"
    "/give_card &lt;tg_id|#id&gt; &lt;card_id&gt; [уровень 0–5]\n"
    "/give_coins &lt;tg_id|#id&gt; &lt;сумма&gt; (можно отрицательную)\n"
    "/set_balance &lt;tg_id|#id&gt; &lt;баланс&gt;\n"
    "/mm_stop и /mm_start — остановить или запустить подбор\n"
    "/cancel_match &lt;id&gt; — отменить зависший матч (без наград)\n"
    "/replay &lt;id&gt; — воспроизвести матч по seed и выгрузить JSON\n"
    "/broadcast &lt;текст&gt; — рассылка (с подтверждением)\n"
    "/errors — последние ошибки"
)


def build_router(admin_ids: frozenset[int]) -> Router:
    router = Router(name="admin")
    router.message.filter(F.from_user.id.in_(admin_ids))
    router.callback_query.filter(F.from_user.id.in_(admin_ids))

    def args(command: CommandObject, n: int) -> list[str]:
        parts = (command.args or "").split()
        if len(parts) < n:
            raise GameError("Не хватает аргументов. Справка: /admin")
        return parts

    async def run(message: Message, coro_factory) -> None:
        try:
            text = await coro_factory()
        except GameError as exc:
            text = "⚠️ " + exc.message
        except ValueError:
            text = "⚠️ Неверный формат числа."
        await message.answer(text)

    @router.message(Command("admin"))
    async def cmd_admin(message: Message) -> None:
        await message.answer(ADMIN_HELP)

    @router.message(Command("user"))
    async def cmd_user(message: Message, command: CommandObject, sf) -> None:
        async def do():
            (ref,) = args(command, 1)[:1]
            async with sf() as s:
                info = await admin.user_info(s, ref)
            u = info.user
            return (
                f"👤 #{u.id} · tg {u.tg_id} · {escape(u.display_name)}\n"
                f"Сторона: {u.side} · рейтинг {u.rating} · монеты {u.coins}\n"
                f"Матчи {u.matches_played} (В {u.wins} / ПОТ {u.ot_losses} / П {u.losses})\n"
                f"Карточки: {info.cards} · активный матч: {u.active_match_id or '—'}\n"
                f"Создан: {u.created_at:%Y-%m-%d %H:%M} UTC · бан: {'да' if u.is_banned else 'нет'}"
            )

        await run(message, do)

    @router.message(Command("find_card"))
    async def cmd_find(message: Message, command: CommandObject, sf) -> None:
        async def do():
            query = (command.args or "").strip()
            if not query:
                raise GameError("Укажите фамилию: /find_card mcdavid")
            async with sf() as s:
                rows = await admin.search_templates(s, query)
            if not rows:
                return "Ничего не найдено."
            return "\n".join(f"<code>{t.id}</code> · {t.position} · {t.base_ovr}" for t in rows)

        await run(message, do)

    @router.message(Command("give_card"))
    async def cmd_give_card(message: Message, command: CommandObject, sf) -> None:
        async def do():
            parts = args(command, 2)
            level = int(parts[2]) if len(parts) > 2 else 0
            async with sf() as s, s.begin():
                user, card = await admin.give_card(
                    s, message.from_user.id, parts[0], parts[1], level
                )
            return f"✅ Выдано игроку #{user.id}: {escape(card.name)} ({card.collection_name}, OVR {card.ovr})"

        await run(message, do)

    @router.message(Command("give_coins"))
    async def cmd_give_coins(message: Message, command: CommandObject, sf) -> None:
        async def do():
            parts = args(command, 2)
            async with sf() as s, s.begin():
                user = await admin.give_coins(s, message.from_user.id, parts[0], int(parts[1]))
            return f"✅ Баланс игрока #{user.id}: {user.coins} 🪙"

        await run(message, do)

    @router.message(Command("set_balance"))
    async def cmd_set_balance(message: Message, command: CommandObject, sf) -> None:
        async def do():
            parts = args(command, 2)
            async with sf() as s, s.begin():
                user = await admin.set_balance(s, message.from_user.id, parts[0], int(parts[1]))
            return f"✅ Баланс игрока #{user.id} установлен: {user.coins} 🪙"

        await run(message, do)

    @router.message(Command("mm_stop", "mm_start"))
    async def cmd_mm(message: Message, command: CommandObject, sf) -> None:
        enabled = command.command == "mm_start"
        async with sf() as s, s.begin():
            await admin.toggle_matchmaking(s, message.from_user.id, enabled)
        await message.answer(
            "✅ Подбор матчей "
            + ("запущен." if enabled else "остановлен. Идущие матчи доигрываются.")
        )

    @router.message(Command("cancel_match"))
    async def cmd_cancel(message: Message, command: CommandObject, sf, notifier) -> None:
        async def do():
            match_id = int(args(command, 1)[0])
            async with sf() as s, s.begin():
                await admin.admin_cancel_match(s, message.from_user.id, match_id)
            await notifier.match_updated(match_id)
            return f"✅ Матч #{match_id} отменён, игроки освобождены."

        await run(message, do)

    @router.message(Command("replay"))
    async def cmd_replay(message: Message, command: CommandObject, sf) -> None:
        try:
            match_id = int(args(command, 1)[0])
        except (GameError, ValueError):
            await message.answer("Использование: /replay &lt;id матча&gt;")
            return
        async with sf() as s:
            match = await s.get(Match, match_id)
            if match is None:
                await message.answer("Матч не найден.")
                return
            segments = await load_segments(s, match_id)
        data = export_for_replay(match, segments)
        state, _ = replay(
            data["seed"],
            Lineup.from_list(data["home_lineup"]),
            Lineup.from_list(data["away_lineup"]),
            [(Tactic(h), Tactic(a)) for h, a in data["tactics"]],
        )
        got = [state.home.score, state.away.score]
        verdict = "✅ совпадает" if data["final_score"] in (None, got) else "❌ НЕ совпадает"
        await message.answer_document(
            BufferedInputFile(
                json.dumps(data, ensure_ascii=False, indent=1).encode(), f"match_{match_id}.json"
            ),
            caption=(
                f"Матч #{match_id} · seed {match.seed} · движок {match.engine_version}\n"
                f"Пересчёт: {got[0]}:{got[1]} · в базе: {data['final_score']} · {verdict}\n"
                "Локально: python -m hockey_bot.sim replay match_N.json"
            ),
        )

    @router.message(Command("errors"))
    async def cmd_errors(message: Message, sf) -> None:
        async with sf() as s:
            rows = (await s.scalars(select(ErrorLog).order_by(ErrorLog.id.desc()).limit(5))).all()
        if not rows:
            await message.answer("Ошибок нет 🎉")
            return
        await message.answer(
            "\n\n".join(
                f"#{r.id} {r.created_at:%m-%d %H:%M} · {escape(r.where)} · {escape(r.error_type)}\n"
                f"{escape(r.message[:300])}"
                for r in rows
            )
        )

    @router.message(Command("broadcast"))
    async def cmd_broadcast(message: Message, command: CommandObject, sf) -> None:
        text = (command.args or "").strip()
        if not text:
            await message.answer(
                "Использование: /broadcast &lt;текст&gt;. HTML-разметка Telegram разрешена."
            )
            return
        async with sf() as s, s.begin():
            row = Broadcast(admin_tg_id=message.from_user.id, text=text, status="pending")
            s.add(row)
            await s.flush()
            recipients = len(await admin.broadcast_recipients(s))
            bid = row.id
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text=f"✅ Отправить ({recipients})",
                        callback_data=AdminCb(action="bc_go", ref=bid).pack(),
                    ),
                    InlineKeyboardButton(
                        text="✖️ Отмена", callback_data=AdminCb(action="bc_no", ref=bid).pack()
                    ),
                ]
            ]
        )
        await message.answer(f"📣 Предпросмотр рассылки #{bid}:\n\n{text}", reply_markup=kb)

    @router.callback_query(AdminCb.filter(F.action.in_({"bc_go", "bc_no"})))
    async def on_broadcast(query: CallbackQuery, callback_data: AdminCb, sf, bot: Bot) -> None:
        async with sf() as s, s.begin():
            row = await s.get(Broadcast, callback_data.ref, with_for_update=True)
            if row is None or row.status != "pending":
                await query.answer("Эта рассылка уже обработана.", show_alert=True)
                return
            row.status = "sending" if callback_data.action == "bc_go" else "cancelled"
            text = row.text
            await admin.audit(
                s,
                query.from_user.id,
                "broadcast",
                None,
                {"broadcast_id": row.id, "action": row.status},
            )
        if callback_data.action == "bc_no":
            await query.answer("Отменено")
            return
        await query.answer("Рассылка запущена")
        asyncio.create_task(_send_broadcast(bot, sf, callback_data.ref, text, query.from_user.id))

    return router


async def _send_broadcast(bot: Bot, sf, broadcast_id: int, text: str, admin_chat: int) -> None:
    async with sf() as s:
        recipients = await admin.broadcast_recipients(s)
    sent = failed = 0
    for chat_id in recipients:
        try:
            await bot.send_message(chat_id, text)
            sent += 1
        except TelegramRetryAfter as exc:
            await asyncio.sleep(exc.retry_after)
            failed += 1
        except TelegramForbiddenError:
            failed += 1
        except Exception:
            log.warning("broadcast send failed", exc_info=True)
            failed += 1
        await asyncio.sleep(0.05)  # ~20 messages per second, below Telegram limits
    async with sf() as s, s.begin():
        row = await s.get(Broadcast, broadcast_id)
        row.status, row.sent, row.failed, row.finished_at = "done", sent, failed, datetime.now(UTC)
    await bot.send_message(
        admin_chat, f"📣 Рассылка #{broadcast_id} завершена: доставлено {sent}, ошибок {failed}."
    )
