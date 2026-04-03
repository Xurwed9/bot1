import os
from dotenv import load_dotenv
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
GROQ_API = os.getenv("GROQ_API")
DB_URL=os.getenv('DB_URL')

from sqlalchemy import create_engine
db_url=DB_URL
engine=create_engine(db_url)
# models.py
from sqlalchemy import Column,Integer,BigInteger,String,ForeignKey,Text,DateTime
from sqlalchemy.orm import declarative_base,sessionmaker
from datetime import datetime

Base=declarative_base()

class Products(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True)
    name = Column(String(80), nullable=False)
    description = Column(String)
    price = Column(Integer, nullable=False)
    emoji = Column(String(10), nullable=False)


class Orders(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True)
    tg_id = Column(BigInteger)
    product_id = Column(Integer, ForeignKey("products.id"))
    full_name = Column(String(100), nullable=False)
    delivery_address = Column(Text, nullable=False)
    phone_number = Column(String(20), nullable=False)
    quantity=Column(Integer,default=1)
    
    order_date = Column(DateTime, default=datetime.now)
Base.metadata.create_all(engine)
Session=sessionmaker(bind=engine)
session=Session()
# session.add_all([
#     Products(name="Bread", description="Fresh warm bread", price=5, emoji="🍞"),
#     Products(name="Milk", description="Fresh milk 1L", price=10, emoji="🥛"),
#     Products(name="Eggs", description="10 eggs pack", price=15, emoji="🥚"),
#     Products(name="Cheese", description="Local cheese", price=25, emoji="🧀"),
#     Products(name="Beef", description="Beef meat 1kg", price=80, emoji="🥩"),
#     Products(name="Apple", description="Red apple", price=8, emoji="🍎"),
#     Products(name="Banana", description="Sweet banana", price=12, emoji="🍌"),
#     Products(name="Potato", description="Potato 1kg", price=6, emoji="🥔"),
#     Products(name="Tomato", description="Fresh tomato", price=14, emoji="🍅"),
#     Products(name="Soft Drink", description="Cola 1L", price=12, emoji="🥤")
# ])
session.commit()
# main.py
import asyncio
from aiogram import Bot,Dispatcher,F
from aiogram.types import (Message,ReplyKeyboardMarkup,KeyboardButton,InlineKeyboardMarkup,
                           InlineKeyboardButton,CallbackQuery)
from aiogram.filters import Command
from aiogram.fsm.state import StatesGroup,State
from aiogram.fsm.context import FSMContext
from groq import Client

class OrderState(StatesGroup):
    fullname=State()
    address=State()
    phone=State()
    quantity=State()

class UpdateState(StatesGroup):
    quantity = State()

dp=Dispatcher()
bot=Bot(BOT_TOKEN)

def main_buttons():
    markup=ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 View Products"), KeyboardButton(text="🛒 My orders")],
            [KeyboardButton(text="📊 Total Orders"),KeyboardButton(text="ℹ️ About Us")],
            [KeyboardButton(text="❌ Cancel")],
        ],
        resize_keyboard=True
    )
    return markup

def cancel_btn():
    markup=ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="❌ Cancel")],
        ],
        resize_keyboard=True
    )
    return markup

@dp.message(Command("start"))
async def start(message:Message):
    await message.answer("👋 Welcome to Sabad Bot!")
    await message.answer("Please choose an option below",reply_markup=main_buttons())

@dp.message(Command("cancel"))
@dp.message(F.text == "❌ Cancel")
async def cancel(message:Message,state:FSMContext):
    await state.clear()
    await message.answer("🚫 Order canceled. Returning to main menu.",reply_markup=main_buttons())

@dp.message(F.text=="📱 View Products")
async def view_order(message:Message):
    try:
        products=session.query(Products).all()
        if not products:
            await message.answer("You don't have any products yet")
            return
        else:
            markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text=f"{i.emoji} {i.name} ({i.price} TJS)",
                                          callback_data=f"product_{i.id}")]
                                          for i in products
                ]
            )
            await message.answer("chose ur product",reply_markup=markup)
    except Exception as e:
        print(e,'error')

@dp.callback_query(F.data.startswith("product_"))
async def po(call:CallbackQuery):
    await call.answer()
    id_pro=int(call.data.split("_")[1])
    try:
        products=session.query(Products).filter(Products.id==id_pro).first()
        text=(
            f"Product: {products.emoji} {products.name}\n\n"
            f"📝 Description: {products.description}\n"
            f"💰 Price: {products.price}"
        )
        await call.message.answer("Would you like to order this product?")
        markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="✅ Order Now",callback_data=f"order_{id_pro}")]
            ]
        )
        await call.message.answer(text,reply_markup=markup)
    except Exception as e:
        print(e,'error')

@dp.callback_query(F.data.startswith("order_"))
async def order_(call:CallbackQuery,state:FSMContext):
    await call.answer()
    id_pro=int(call.data.split("_")[1])
    await state.update_data(product_id=id_pro)
    await call.message.answer("👤 Please enter your full name:")
    await state.set_state(OrderState.fullname)

@dp.message(OrderState.fullname)
async def get_full_name(message:Message,state:FSMContext):
    await state.update_data(fullname=message.text)
    await message.answer("📍 Please enter your delivery address:")
    await state.set_state(OrderState.address)

@dp.message(OrderState.address)
async def get_order(message:Message,state:FSMContext):
    await state.update_data(address=message.text)
    await message.answer(" Enter your phone number:")
    await state.set_state(OrderState.phone)

@dp.message(OrderState.phone)
async def get_phone(message:Message,state:FSMContext):
    await state.update_data(phone=message.text)
    await message.answer("🔢 How many items would you like to order? (Enter number)")
    await state.set_state(OrderState.quantity)

@dp.message(OrderState.quantity)
async def get_quant(message: Message, state: FSMContext):
    if not message.text.isdigit() or int(message.text) < 1:
        await message.answer('❌ Please enter a valid quantity (1 or more).')
        return 
    try:
        quantity = int(message.text)
        data = await state.get_data()
        product = session.query(Products).filter(Products.id == data['product_id']).first()
        if not product:
            await message.answer("❌ Product not found.")
            return
        total_price = product.price * quantity
        new_order = Orders(
            tg_id=message.from_user.id,
            product_id=data['product_id'],
            full_name=data['fullname'],
            delivery_address=data['address'],
            phone_number=data['phone'],
            quantity=quantity,
        )
        session.add(new_order)
        session.commit()
        text = (
            f"✅ Order placed successfully!\n\n"
            f"{product.emoji} Item: {product.name}\n"
            f"👤 Name: {data['fullname']}\n"
            f"📍 Address: {data['address']}\n"
            f"📱 Phone: {data['phone']}\n"
            f"🔢 Quantity: {quantity}\n"
            f"💰 Total: {total_price} TJS"
        )
        await message.answer(text,reply_markup=main_buttons())
        await state.clear()
    except Exception as e:
        print(e, 'error')
        session.rollback()

@dp.message(F.text == "🛒 My orders")
async def my_orders(message: Message):
    user_id = message.from_user.id
    orders = session.query(Orders).filter(Orders.tg_id == user_id).all()
    if not orders:
        await message.answer("❌ You don't have any orders yet")
        return
    for order in orders:
        product = session.query(Products).filter(Products.id == order.product_id).first()
        text = (
            f"{product.emoji} Product: {product.name}\n"
            f"🔢 Quantity: {order.quantity}\n"
            f"💰 Total: {product.price * order.quantity} TJS\n"
            f"📅 Date: {order.order_date.strftime('%Y-%m-%d %H:%M')}"
        )
        markup = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="🗑 Delete",
                        callback_data=f"delete_{order.id}"
                    ),
                    InlineKeyboardButton(
                        text="⚙️ Update",
                        callback_data=f"update_{order.id}"
                    )
                ]
            ]
        )
        await message.answer(text, reply_markup=markup)

@dp.callback_query(F.data.startswith("delete_"))
async def delete_order(call: CallbackQuery):
    await call.answer()
    order_id = int(call.data.split("_")[1])
    order = session.query(Orders).filter(Orders.id == order_id).first()
    if not order:
        await call.message.answer("❌ Order not found")
        return
    session.delete(order)
    session.commit()
    await call.message.answer("🗑 Order deleted successfully")

@dp.callback_query(F.data.startswith("update_"))
async def update_order(call: CallbackQuery, state: FSMContext):
    await call.answer()
    order_id = int(call.data.split("_")[1])
    await state.update_data(order_id=order_id)
    await call.message.answer("🔢 Enter new quantity:")
    await state.set_state(UpdateState.quantity)

@dp.message(UpdateState.quantity)
async def update_quantity(message: Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Enter valid number")
        return
    data = await state.get_data()
    order = session.query(Orders).filter(Orders.id == data['order_id']).first()
    if not order:
        await message.answer("❌ Order not found")
        return
    order.quantity = int(message.text)
    session.commit()
    await message.answer("✅ Order updated successfully", reply_markup=main_buttons())
    await state.clear()

@dp.message(F.text == "📊 Total Orders")
async def total_orders(message: Message):
    user_id = message.from_user.id
    orders = session.query(Orders).filter(Orders.tg_id == user_id).all()
    if not orders:
        await message.answer("❌ You don't have any orders yet")
        return
    text = "🧾 Your all orders:\n\n"
    total_sum = 0
    for order in orders:
        product = session.query(Products).filter(Products.id == order.product_id).first()
        if not product:
            continue
        item_total = product.price * order.quantity
        total_sum += item_total
        text += (
            f"{product.emoji} {product.name}\n"
            f"🔢 Quantity: {order.quantity}\n"
            f"💰 Price: {item_total} TJS\n\n"
        )
    text += f"====================\n"
    text += f"💵 TOTAL: {total_sum} TJS"
    await message.answer(text)

@dp.message(F.text == "ℹ️ About Us")
async def about_us(message: Message):
    text = (
        "ℹ️ About Us\n\n"
        "📍 Address: Profsoyuz\n"
        "📞 Phone: 000333777\n\n"
        "🤝 We are always happy to serve you!"
    )
    await message.answer(text)

client = Client(api_key=GROQ_API)

menu_items = session.query(Products).all()
menu_text = ""
for m in menu_items:
    menu_text += f"{m.emoji} {m.name} - {m.price} TJS\n"


AI_PROMPT = f"""

Rules:
1. Always respond politely, clearly, and briefly.
2. If user writes in Tajik, reply in Tajik. If in Russian, reply in Russian. Otherwise, reply in English.
3. Use emojis appropriately to make the chat friendly.
4. Only suggest food from this menu:
🍞 Bread - 5 TJS
🥛 Milk - 10 TJS
🥚 Eggs - 15 TJS
🧀 Cheese - 25 TJS
🥩 Beef - 80 TJS
🍎 Apple - 8 TJS
🍌 Banana - 12 TJS
🥔 Potato - 6 TJS
🍅 Tomato - 14 TJS
🥤 Soft Drink - 12 TJS
5. Always recommend the user to order using the "✅ Order Now" button.
6. Never suggest items that are not on the menu.
7. Respond to greetings, questions about the menu, and casual chat.
8. Keep answers short, friendly, and actionable.
9. Never go off-topic. Only talk about restaurant, menu, or ordering.

Example interactions:
User: "Hello"
AI: "Hello! You can order bread and milk 🍞🥛. ✅ Order Now"
User: "Хушо омадед ба мағозаи шумо"
AI: "Салом! Шумо метавонед нон ва шир фармоиш диҳед 🍞🥛. ✅ Order Now"
User: "What drinks do you have?"
AI: "We have Soft Drink 🥤 for 12 TJS. ✅ Order Now"
User: "How are you?"
AI: "I'm fine, thank you! 😊 You can check our menu and order anytime! ✅ Order Now"

Remember: Always provide correct names and prices from the menu. Always use friendly emojis. Never lie or make up menu items.
"""

@dp.message()
async def ai_answer(message: Message):
    try:
        chat_completion = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {"role": "system", "content": AI_PROMPT},
                {"role": "user", "content": message.text}
            ],
            temperature=0.7,
            max_tokens=500,
            top_p=0.9,
            stream=False,
        )

        ai_response = chat_completion.choices[0].message.content
        await message.answer(ai_response,reply_markup=main_buttons())

    except Exception as e:
        print("AI Error:", e)
        await message.answer("❌ AI is currently unavailable.")

async def main():
    print("bot start")
    await dp.start_polling(bot)

if __name__=="__main__":
    asyncio.run(main())