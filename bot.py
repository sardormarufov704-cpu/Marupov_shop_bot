import asyncio
import os
import sqlite3
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
DB = "shop.db"

def db():
    con = sqlite3.connect(DB)
    con.execute("""CREATE TABLE IF NOT EXISTS users(
        user_id INTEGER PRIMARY KEY, balance REAL DEFAULT 0)""")
    con.execute("""CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT, description TEXT, price REAL, active INTEGER DEFAULT 1)""")
    con.execute("""CREATE TABLE IF NOT EXISTS orders(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER, product_id INTEGER, status TEXT DEFAULT 'Нав')""")
    con.commit()
    return con

def main_menu():
    b = InlineKeyboardBuilder()
    buttons = [
        ("🛍️ Каталоги маҳсулот", "catalog"),
        ("💰 Ҳамёни ман", "wallet"),
        ("➕ Пур кардани ҳисоб", "topup"),
        ("📦 Фармоишҳои ман", "orders"),
        ("📞 Тамос бо мо", "contact"),
    ]
    for label, data in buttons:
        b.button(text=label, callback_data=data)
    b.adjust(1)
    return b.as_markup()

def admin_menu():
    b = InlineKeyboardBuilder()
    b.button(text="➕ Иловаи маҳсулот", callback_data="admin_add_help")
    b.button(text="📦 Фармоишҳо", callback_data="admin_orders")
    b.button(text="📊 Омори мағоза", callback_data="admin_stats")
    b.adjust(1)
    return b.as_markup()

async def start(message: Message):
    con = db()
    con.execute("INSERT OR IGNORE INTO users(user_id) VALUES(?)", (message.from_user.id,))
    con.commit()
    con.close()
    await message.answer(
        "👑 <b>Хуш омадед ба Marupov_shop!</b>\n\n"
        "Мағозаи рақамии шумо. Маҳсулоти дилхоҳро интихоб кунед.\n\n"
        "📩 Дастгирӣ: @tg_marupov",
        reply_markup=main_menu(), parse_mode="HTML"
    )

async def callbacks(call: CallbackQuery):
    data = call.data
    con = db()
    if data == "catalog":
        rows = con.execute("SELECT id,name,description,price FROM products WHERE active=1").fetchall()
        if not rows:
            await call.message.edit_text(
                "🛍️ Ҳоло маҳсулот илова нашудааст.\nЛутфан баъдтар боз бинед.",
                reply_markup=main_menu()
            )
        else:
            kb = InlineKeyboardBuilder()
            for pid, name, desc, price in rows:
                kb.button(text=f"{name} — {price:g} сомонӣ", callback_data=f"buy:{pid}")
            kb.button(text="⬅️ Меню", callback_data="home")
            kb.adjust(1)
            await call.message.edit_text("🛍️ <b>Каталоги маҳсулот</b>\nМаҳсулотро интихоб кунед:",
                                         reply_markup=kb.as_markup(), parse_mode="HTML")
    elif data == "wallet":
        row = con.execute("SELECT balance FROM users WHERE user_id=?", (call.from_user.id,)).fetchone()
        balance = row[0] if row else 0
        await call.message.edit_text(f"💰 <b>Ҳамёни ман</b>\n\nБақияи шумо: <b>{balance:.2f} сомонӣ</b>",
                                     reply_markup=main_menu(), parse_mode="HTML")
    elif data == "topup":
        await call.message.edit_text(
            "➕ <b>Пур кардани ҳисоб</b>\n\nБарои пур кардани ҳисоб ба @tg_marupov нависед.\n"
            "Пардохт танҳо баъди тасдиқи администратор ба ҳисоб илова мешавад.",
            reply_markup=main_menu(), parse_mode="HTML")
    elif data == "orders":
        rows = con.execute(
            "SELECT o.id,p.name,o.status FROM orders o LEFT JOIN products p ON p.id=o.product_id "
            "WHERE o.user_id=? ORDER BY o.id DESC LIMIT 10", (call.from_user.id,)
        ).fetchall()
        if rows:
            txt = "📦 <b>Фармоишҳои ман</b>\n\n" + "\n".join(
                f"#{oid} — {name or 'Маҳсулот'} — {status}" for oid, name, status in rows)
        else:
            txt = "📦 Шумо ҳоло фармоиш надоред."
        await call.message.edit_text(txt, reply_markup=main_menu(), parse_mode="HTML")
    elif data == "contact":
        await call.message.edit_text("📞 Барои кӯмак ба администратор нависед: @tg_marupov",
                                     reply_markup=main_menu())
    elif data == "home":
        await call.message.edit_text("👑 <b>Marupov_shop</b>\nМенюи асосӣ:", reply_markup=main_menu(),
                                     parse_mode="HTML")
    elif data.startswith("buy:"):
        pid = int(data.split(":")[1])
        product = con.execute("SELECT name,price FROM products WHERE id=? AND active=1", (pid,)).fetchone()
        if not product:
            await call.answer("Маҳсулот ёфт нашуд.", show_alert=True)
        else:
            cur = con.execute("INSERT INTO orders(user_id,product_id) VALUES(?,?)",
                              (call.from_user.id, pid))
            con.commit()
            await call.message.edit_text(
                f"✅ Фармоиши шумо қабул шуд!\n\nМаҳсулот: {product[0]}\n"
                f"Нарх: {product[1]:g} сомонӣ\nРақами фармоиш: #{cur.lastrowid}\n\n"
                "Администратор бо шумо тамос мегирад.",
                reply_markup=main_menu())
    elif data == "admin_add_help":
        await call.message.answer(
            "Барои илова кардани маҳсулот фармони зеринро фиристед:\n"
            "<code>/add Ном | Тавсиф | Нарх</code>\n"
            "Мисол: <code>/add 100 алмос | Барои Free Fire | 12</code>",
            parse_mode="HTML")
    elif data == "admin_orders":
        if call.from_user.id != ADMIN_ID:
            await call.answer("Дастрасӣ нест.", show_alert=True)
        else:
            rows = con.execute(
                "SELECT o.id,o.user_id,p.name,o.status FROM orders o "
                "LEFT JOIN products p ON p.id=o.product_id ORDER BY o.id DESC LIMIT 20").fetchall()
            txt = "📦 Фармоишҳои охирин:\n\n" + ("\n".join(
                f"#{r[0]} | {r[1]} | {r[2]} | {r[3]}" for r in rows) if rows else "Ҳоло фармоиш нест.")
            await call.message.answer(txt)
    elif data == "admin_stats":
        if call.from_user.id != ADMIN_ID:
            await call.answer("Дастрасӣ нест.", show_alert=True)
        else:
            users = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            products = con.execute("SELECT COUNT(*) FROM products WHERE active=1").fetchone()[0]
            orders = con.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
            await call.message.answer(f"📊 Омори мағоза\nМуштариён: {users}\nМаҳсулот: {products}\nФармоишҳо: {orders}")
    con.close()
    await call.answer()

async def add_product(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    try:
        raw = message.text.removeprefix("/add").strip()
        name, desc, price = [x.strip() for x in raw.split("|")]
        price = float(price.replace(",", "."))
        con = db()
        con.execute("INSERT INTO products(name,description,price) VALUES(?,?,?)", (name, desc, price))
        con.commit()
        con.close()
        await message.answer(f"✅ Маҳсулот илова шуд: {name} — {price:g} сомонӣ")
    except Exception:
        await message.answer("Формат нодуруст аст.\nМисол: /add 100 алмос | Барои Free Fire | 12")

async def admin(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("Ин бахш танҳо барои администратор аст.")
        return
    await message.answer("👑 Панели администратор", reply_markup=admin_menu())

async def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN дар файли .env гузошта нашудааст.")
    db().close()
    bot = Bot(TOKEN)
    dp = Dispatcher()
    dp.message.register(start, CommandStart())
    dp.message.register(add_product, F.text.startswith("/add"))
    dp.message.register(admin, F.text == "/admin")
    dp.callback_query.register(callbacks)
    print("Marupov_shop фаъол шуд.")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
