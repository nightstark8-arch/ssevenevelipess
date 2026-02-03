import logging
from telegram import ReplyKeyboardMarkup, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application, CommandHandler, ContextTypes, CallbackQueryHandler, 
    MessageHandler, filters, ConversationHandler
)

import os
BOT_TOKEN=os.getenv("BOT_TOKEN")

ENVELOPES_CONFIG = {
    "НЕОБХОДИМЫЕ РАСХОДЫ (55%)": 0.55,
    "ДОЛГОСРОЧНЫЕ ПОКУПКИ (10%)": 0.10,
    "ОБРАЗОВАНИЕ (10%)": 0.10,
    "ИНВЕСТИЦИИ (10%)": 0.10,
    "РАЗВЛЕЧЕНИЯ (10%)": 0.10,
    "ПОДАРКИ/БЛАГОТВОРИТЕЛЬНОСТЬ (5%)": 0.05,
    "РЕЗЕРВ (0%)": 0.00,
}

ENVELOPE_NAMES = list(name.split(' (')[0] for name in ENVELOPES_CONFIG.keys()) 


MAIN_MENU_BUTTONS = [
    ["💰 Начать распределение", "✉️ Мои конверты"],
    ["❓ FAQ", "👤 Связаться с админом"],
]


INPUT_INCOME, CHOOSE_OPTION, MANUAL_DISTRIBUTION = range(3)


ENVELOPE_MENU, ENVELOPE_ACTION, ENVELOPE_INPUT = range(10, 13)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Отправляет приветственное сообщение и главное меню."""
    reply_markup = ReplyKeyboardMarkup(MAIN_MENU_BUTTONS, resize_keyboard=True, one_time_keyboard=False)
    
    welcome_text = (
        "👋 **Добро пожаловать в бот '7 Конвертов'!**\n\n"
        "Я помогу вам эффективно распределить ваш доход по 7 финансовым категориям "
        "для достижения финансовой свободы.\n\n"
        "Выберите действие в меню:"
    )

    await update.message.reply_text(welcome_text, reply_markup=reply_markup, parse_mode='Markdown')
    return ConversationHandler.END 

async def handle_faq(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Отправляет ответ на FAQ."""
    faq_text = (
        "**❓ Часто задаваемые вопросы (FAQ)**\n\n"
        "**Что такое метод 7 конвертов?**\n"
        "Это система распределения дохода по 7 категориям (конвертам) "
        "с фиксированными процентными долями для каждой цели.\n\n"
        "**Как происходит распределение?**\n"
        "Вы вводите общую сумму, и бот предлагает автораспределение. Вы можете изменить его вручную.\n\n"
        "**Могу ли я изменить названия конвертов?**\n"
        "Да, в разделе '✉️ Мои конверты'."
    )
    await update.message.reply_text(faq_text, parse_mode='Markdown')

async def handle_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Отправляет сообщение о связи с админом."""
    admin_text = (
        "**👤 Связь с администратором**\n\n"
        "Ваш запрос передан администратору. Мы свяжемся с вами в ближайшее время!"
    )
    await update.message.reply_text(admin_text, parse_mode='Markdown')


async def start_distribution(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """[Состояние 0] Запрашивает сумму дохода."""
    await update.message.reply_text("Отлично! Напишите, пожалуйста, **общую сумму вашего дохода** (только число).")
    return INPUT_INCOME 

async def input_income(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """[Состояние 1] Получает сумму дохода, рассчитывает распределение и предлагает его пользователю."""
    try:
        income = float(update.message.text.replace(',', '.'))
        if income <= 0:
            raise ValueError
    except ValueError:
        await update.message.reply_text("Пожалуйста, введите корректное положительное число.")
        return INPUT_INCOME 
        
    context.user_data['current_income'] = income
    

    distribution = {}
    total_check = 0
    distribution_text = "**💰 Автоматическое распределение дохода:**\n\n"
    
    for name, ratio in ENVELOPES_CONFIG.items():
        short_name = name.split(' (')[0]
        amount = round(income * ratio, 2)
        distribution[short_name] = amount
        total_check += amount
        distribution_text += f"**{short_name}:** {amount:,.2f} ₽\n"
        
    context.user_data['temp_distribution'] = distribution
    
    distribution_text += f"\n**Сумма для распределения:** {income:,.2f} ₽\n"
    distribution_text += f"**Распределено:** {total_check:,.2f} ₽\n"
    
    keyboard = [
        [InlineKeyboardButton("✅ Согласен, принять", callback_data="accept_distribution")],
        [InlineKeyboardButton("✏️ Ввести вручную", callback_data="manual_distribution")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(distribution_text, reply_markup=reply_markup, parse_mode='Markdown')
    return CHOOSE_OPTION 

async def handle_distribution_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """[Состояние 2] Обрабатывает выбор пользователя (Согласен/Изменить)."""
    query = update.callback_query
    await query.answer()

    if query.data == "accept_distribution":
        final_distribution = context.user_data.get('temp_distribution', {})
        context.user_data['my_envelopes'] = final_distribution 
        
        await query.edit_message_text("✅ **Распределение принято и сохранено!** Теперь эти суммы доступны в разделе '✉️ Мои конверты'.")
        return ConversationHandler.END 

    elif query.data == "manual_distribution":
        context.user_data['temp_distribution'] = {} 
        context.user_data['current_envelope_index'] = 0 
        first_envelope_name = ENVELOPE_NAMES[0]
        income = context.user_data['current_income']
        
        await query.edit_message_text(f"✏️ **Режим ручного ввода.**\n\n"
                                      f"Введите сумму для категории **{first_envelope_name}** (Остаток: {income:,.2f} ₽):", parse_mode='Markdown')
        return MANUAL_DISTRIBUTION 

async def handle_manual_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """[Состояние 3] Получает сумму для текущего конверта и переходит к следующему."""
    
    income = context.user_data['current_income']
    distribution = context.user_data.get('temp_distribution', {})
    
    
    current_index_to_save = context.user_data.get('current_envelope_index', 0)
    current_envelope_name = ENVELOPE_NAMES[current_index_to_save] 
    
    try:
        amount = float(update.message.text.replace(',', '.'))
        if amount < 0:
            raise ValueError("Сумма должна быть положительной.")
            
        distributed_sum = sum(distribution.values())
        remaining_income = income - distributed_sum
        
        # Проверяем, что введенная сумма не превышает оставшийся доход
        if amount > remaining_income:
            await update.message.reply_text(f"Сумма {amount:,.2f} ₽ превышает оставшийся доход ({remaining_income:,.2f} ₽). "
                                            f"Пожалуйста, введите корректную сумму для **{current_envelope_name}**.")
            return MANUAL_DISTRIBUTION

    except ValueError:
        await update.message.reply_text(f"Пожалуйста, введите корректное число для суммы категории **{current_envelope_name}**.")
        return MANUAL_DISTRIBUTION 

    distribution[current_envelope_name] = amount
    context.user_data['temp_distribution'] = distribution
    
    context.user_data['current_envelope_index'] = current_index_to_save + 1
    
    distributed_sum += amount
    remaining_income = income - distributed_sum
    next_index = context.user_data['current_envelope_index']
    
    if next_index < len(ENVELOPE_NAMES):
        next_envelope_name = ENVELOPE_NAMES[next_index]
        await update.message.reply_text(f"✅ Сумма для **{current_envelope_name}** сохранена ({amount:,.2f} ₽).\n\n"
                                        f"Введите сумму для категории **{next_envelope_name}** (Остаток: {remaining_income:,.2f} ₽):", parse_mode='Markdown')
        return MANUAL_DISTRIBUTION 

    else:
    
        
        distribution_text = "**✅ Распределение завершено и сохранено!**\n\n"
        for name, amount in distribution.items():
            distribution_text += f"**{name}:** {amount:,.2f} ₽\n"
        
        distribution_text += f"\n**Остаток от дохода:** {remaining_income:,.2f} ₽"
        
        if 'my_envelopes' not in context.user_data:
             context.user_data['my_envelopes'] = {}
        context.user_data['my_envelopes'].update(distribution)

        await update.message.reply_text(distribution_text, parse_mode='Markdown')
        
        del context.user_data['current_income']
        del context.user_data['temp_distribution']
        del context.user_data['current_envelope_index']
        
        return ConversationHandler.END 

async def show_envelopes(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """[Состояние 10 - Вход] Показывает список конвертов в виде кнопок."""
    

    current_envelopes = context.user_data.get('my_envelopes', {k.split(' (')[0]: 0.0 for k in ENVELOPES_CONFIG})
    context.user_data['my_envelopes'] = current_envelopes

    keyboard = []
    for name, amount in current_envelopes.items():
        button_text = f"{name}: {amount:,.2f} ₽"
        # callback_data: ENVELOPE:{краткое_имя_конверта}
        keyboard.append([InlineKeyboardButton(button_text, callback_data=f"ENVELOPE:{name}")])

    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "✉️ **Мои конверты**\n\nВыберите конверт, чтобы управлять им:", 
        reply_markup=reply_markup, 
        parse_mode='Markdown'
    )
    return ENVELOPE_MENU

async def show_envelopes_list_for_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Помощник для обновления сообщения с новым списком конвертов (для кнопки 'Назад')."""
    query = update.callback_query
    
    current_envelopes = context.user_data['my_envelopes']
    
    keyboard = []
    for name, amount in current_envelopes.items():
        button_text = f"{name}: {amount:,.2f} ₽"
        keyboard.append([InlineKeyboardButton(button_text, callback_data=f"ENVELOPE:{name}")])

    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        "✉️ **Мои конверты**\n\nВыберите конверт, чтобы управлять им:", 
        reply_markup=reply_markup, 
        parse_mode='Markdown'
    )
    
async def select_envelope_and_show_actions(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """[Состояние 10] Сохраняет выбранный конверт и показывает доступные действия."""
    query = update.callback_query
    await query.answer()
    
    # Получаем имя конверта из callback_data
    envelope_name = query.data.split(":")[1]
    context.user_data['current_selected_envelope'] = envelope_name
    balance = context.user_data['my_envelopes'].get(envelope_name, 0.0)

    actions_keyboard = [
        [InlineKeyboardButton("📝 Изменить название", callback_data="ACTION:RENAME")],
        [InlineKeyboardButton("➕ Добавить деньги", callback_data="ACTION:ADD")],
        [InlineKeyboardButton("➖ Убавить деньги", callback_data="ACTION:SUBTRACT")],
        [InlineKeyboardButton("⬅️ Назад к конвертам", callback_data="ACTION:BACK_ENVELOPES")],
    ]
    reply_markup = InlineKeyboardMarkup(actions_keyboard)
    
    await query.edit_message_text(
        f"**Управление конвертом '{envelope_name}'**\n\n"
        f"Баланс: {balance:,.2f} ₽\n\n"
        "Выберите действие:", 
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )
    return ENVELOPE_ACTION 

async def handle_envelope_action(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """[Состояние 11] Обрабатывает выбор действия (RENAME/ADD/SUBTRACT/BACK)."""
    query = update.callback_query
    await query.answer()
    
    action = query.data.split(":")[1]
    envelope_name = context.user_data['current_selected_envelope']
    context.user_data['current_action'] = action

    if action == "BACK_ENVELOPES":
        
        await show_envelopes_list_for_callback(update, context) 
        return ENVELOPE_MENU
    
    elif action == "RENAME":
        await query.edit_message_text(f"📝 **Переименование конверта '{envelope_name}'**\n\n"
                                      "Введите **новое название** для этой категории:")
        return ENVELOPE_INPUT
        
    elif action == "ADD":
        await query.edit_message_text(f"➕ **Пополнение конверта '{envelope_name}'**\n\n"
                                      "Введите **сумму** для добавления:")
        return ENVELOPE_INPUT
        
    elif action == "SUBTRACT":
        current_amount = context.user_data['my_envelopes'].get(envelope_name, 0.0)
        await query.edit_message_text(f"➖ **Уменьшение конверта '{envelope_name}'**\n\n"
                                      f"Текущий баланс: {current_amount:,.2f} ₽\n"
                                      "Введите **сумму** для изъятия:")
        return ENVELOPE_INPUT
        
    return ENVELOPE_MENU 

async def handle_value_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """[Состояние 12] Обрабатывает ввод нового значения (имя или сумма) и обновляет конверт."""
    
    action = context.user_data.get('current_action')
    old_name = context.user_data['current_selected_envelope']
    user_data_envelopes = context.user_data['my_envelopes']
    
    success_message = f"**Операция для конверта '{old_name}' выполнена успешно!**"

    if action == "RENAME":
        new_name = update.message.text.strip()
        if not new_name:
            await update.message.reply_text("Название не может быть пустым. Попробуйте еще раз:")
            return ENVELOPE_INPUT
            
       
        if old_name in user_data_envelopes:
            user_data_envelopes[new_name] = user_data_envelopes.pop(old_name)
        
        success_message = f"📝 Название конверта успешно изменено с **'{old_name}'** на **'{new_name}'**."
        
    elif action in ["ADD", "SUBTRACT"]:
        try:
            value = float(update.message.text.replace(',', '.'))
            if value <= 0:
                raise ValueError("Сумма должна быть положительной.")

            current_amount = user_data_envelopes.get(old_name, 0.0)
            
            if action == "ADD":
                user_data_envelopes[old_name] = current_amount + value
                success_message = f"➕ {value:,.2f} ₽ добавлено. Новый баланс: {user_data_envelopes[old_name]:,.2f} ₽."
            
            elif action == "SUBTRACT":
                if current_amount < value:
                    await update.message.reply_text(f"Недостаточно средств. Текущий баланс: {current_amount:,.2f} ₽. Введите сумму не более текущего баланса:")
                    return ENVELOPE_INPUT
                
                user_data_envelopes[old_name] = current_amount - value
                success_message = f"➖ {value:,.2f} ₽ изъято. Новый баланс: {user_data_envelopes[old_name]:,.2f} ₽."
                
        except ValueError:
            await update.message.reply_text("Пожалуйста, введите корректное число для суммы.")
            return ENVELOPE_INPUT
    

    del context.user_data['current_action']
    if 'current_selected_envelope' in context.user_data:
        del context.user_data['current_selected_envelope']
    
   
    await update.message.reply_text(success_message, parse_mode='Markdown')
    reply_markup = ReplyKeyboardMarkup(MAIN_MENU_BUTTONS, resize_keyboard=True, one_time_keyboard=False)
    await update.message.reply_text("Выберите следующее действие в **главном меню**:", reply_markup=reply_markup, parse_mode='Markdown')
    
    return ConversationHandler.END 



def main() -> None:
    """Запускает бота."""
    application = Application.builder().token(BOT_TOKEN).build()
    
 
    distribution_handler = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^💰 Начать распределение$"), start_distribution)],
        states={
            INPUT_INCOME: [MessageHandler(filters.TEXT & ~filters.COMMAND, input_income)],
            CHOOSE_OPTION: [CallbackQueryHandler(handle_distribution_choice)],
            MANUAL_DISTRIBUTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_manual_input)],
        },
        fallbacks=[CommandHandler("start", start)],
    )
    
    envelope_handler = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^✉️ Мои конверты$"), show_envelopes)],
        states={
            ENVELOPE_MENU: [CallbackQueryHandler(select_envelope_and_show_actions, pattern="^ENVELOPE:")],
            ENVELOPE_ACTION: [CallbackQueryHandler(handle_envelope_action, pattern="^ACTION:")],
            ENVELOPE_INPUT: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_value_input)],
        },
        fallbacks=[CommandHandler("start", start)],
    )


    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.Regex("^❓ FAQ$"), handle_faq))
    application.add_handler(MessageHandler(filters.Regex("^👤 Связаться с админом$"), handle_admin))
    
    application.add_handler(distribution_handler)
    application.add_handler(envelope_handler)

    print("Бот запущен. Нажмите Ctrl+C для остановки.")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()