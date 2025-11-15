import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters, CallbackQueryHandler
from database import JSONDatabase
import config

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

class TodoBot:
    def __init__(self, token: str):
        self.application = Application.builder().token(token).build()
        self.db = JSONDatabase()
        self._setup_handlers()
    
    def _setup_handlers(self):
        self.application.add_handler(CommandHandler("start", self.start))
        self.application.add_handler(CommandHandler("help", self.help))
        self.application.add_handler(CommandHandler("newlist", self.create_list))
        self.application.add_handler(CommandHandler("lists", self.show_lists))
        self.application.add_handler(CommandHandler("uselist", self.use_list))
        self.application.add_handler(CommandHandler("add", self.add_task))
        self.application.add_handler(CommandHandler("list", self.list_tasks))
        self.application.add_handler(CommandHandler("all", self.show_all_active_tasks))
        self.application.add_handler(CommandHandler("done", self.complete_task))
        self.application.add_handler(CommandHandler("delete", self.delete_task))
        self.application.add_handler(CommandHandler("dellist", self.delete_list))
        
        # Обработчики для кнопок
        self.application.add_handler(CallbackQueryHandler(self.button_handler, pattern="^main_menu$"))
        self.application.add_handler(CallbackQueryHandler(self.button_handler, pattern="^show_lists$"))
        self.application.add_handler(CallbackQueryHandler(self.button_handler, pattern="^show_all_tasks$"))
        self.application.add_handler(CallbackQueryHandler(self.button_handler, pattern="^show_active_list$"))
        self.application.add_handler(CallbackQueryHandler(self.button_handler, pattern="^create_list$"))
        self.application.add_handler(CallbackQueryHandler(self.button_handler, pattern="^help_btn$"))
        self.application.add_handler(CallbackQueryHandler(self.list_select_handler, pattern="^list_"))
        self.application.add_handler(CallbackQueryHandler(self.task_action_handler, pattern="^task_"))
        
    def _create_main_menu_keyboard(self):
        """Создает главное меню с кнопками"""
        keyboard = [
            [InlineKeyboardButton("📂 Мои списки", callback_data="show_lists")],
            [InlineKeyboardButton("🚨 Все активные задачи", callback_data="show_all_tasks")],
            [InlineKeyboardButton("📋 Активный список", callback_data="show_active_list")],
            [InlineKeyboardButton("➕ Новый список", callback_data="create_list")],
            [InlineKeyboardButton("❓ Помощь", callback_data="help_btn")]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    def _create_lists_keyboard(self, chat_id: int):
        """Создает клавиатуру со списками"""
        lists = self.db.get_lists(chat_id)
        active_list = self.db.get_active_list(chat_id)
        
        keyboard = []
        for list_name in lists:
            tasks = self.db.get_tasks(chat_id, list_name)
            active_tasks = len([t for t in tasks if not t["completed"]])
            
            emoji = "🎯" if list_name == active_list else "📁"
            text = f"{emoji} {list_name} ({active_tasks}⏳)"
            keyboard.append([InlineKeyboardButton(text, callback_data=f"list_{list_name}")])
        
        # Кнопки действий
        keyboard.append([InlineKeyboardButton("➕ Создать список", callback_data="create_list")])
        keyboard.append([InlineKeyboardButton("📊 Все задачи", callback_data="show_all_tasks")])
        keyboard.append([InlineKeyboardButton("🔙 Главное меню", callback_data="main_menu")])
        
        return InlineKeyboardMarkup(keyboard)
    
    def _create_tasks_keyboard(self, chat_id: int, list_name: str):
        """Создает клавиатуру с задачами списка"""
        tasks = self.db.get_tasks(chat_id, list_name)
        active_tasks = [t for t in tasks if not t["completed"]]
        
        keyboard = []
        for task in active_tasks:
            text = f"⏳ {task['text'][:30]}{'...' if len(task['text']) > 30 else ''}"
            keyboard.append([
                InlineKeyboardButton("✅", callback_data=f"task_done_{list_name}_{task['id']}"),
                InlineKeyboardButton("🗑️", callback_data=f"task_delete_{list_name}_{task['id']}"),
                InlineKeyboardButton(text, callback_data=f"task_view_{list_name}_{task['id']}")
            ])
        
        # Кнопки управления
        keyboard.append([InlineKeyboardButton(f"🎯 Сделать активным", callback_data=f"list_select_{list_name}")])
        keyboard.append([InlineKeyboardButton("📂 Все списки", callback_data="show_lists")])
        keyboard.append([InlineKeyboardButton("🔙 Главное меню", callback_data="main_menu")])
        
        return InlineKeyboardMarkup(keyboard)
    
    def _create_simple_back_keyboard(self):
        """Создает простую клавиатуру только с кнопкой возврата"""
        keyboard = [
            [InlineKeyboardButton("🔙 Главное меню", callback_data="main_menu")]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    async def button_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик нажатий на кнопки"""
        query = update.callback_query
        await query.answer()
        
        chat_id = query.message.chat_id
        data = query.data
        
        if data == "main_menu":
            await self.show_main_menu(query)
        elif data == "show_lists":
            await self.show_lists_with_buttons(query, chat_id)
        elif data == "show_all_tasks":
            await self.show_all_active_tasks_with_buttons(query, chat_id)
        elif data == "show_active_list":
            await self.show_active_list_with_buttons(query, chat_id)
        elif data == "create_list":
            await query.edit_message_text(
                "Введите название нового списка:\n\nПример: `работа`\n\nПосле создания используйте /add [задача] чтобы добавить задачи",
                parse_mode='Markdown',
                reply_markup=self._create_simple_back_keyboard()
            )
        elif data == "help_btn":
            await self.show_help_with_buttons(query)
    
    async def list_select_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик выбора списка"""
        query = update.callback_query
        await query.answer()
        
        chat_id = query.message.chat_id
        data = query.data
        
        if data.startswith("list_select_"):
            list_name = data.replace("list_select_", "")
            if self.db.set_active_list(chat_id, list_name):
                await query.edit_message_text(
                    f"✅ Теперь активный список: '{list_name}'\n\nИспользуйте /add [задача] чтобы добавить задачи",
                    reply_markup=self._create_main_menu_keyboard()
                )
        
        elif data.startswith("list_"):
            list_name = data.replace("list_", "")
            await self.show_list_tasks_with_buttons(query, chat_id, list_name)
    
    async def task_action_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик действий с задачами"""
        query = update.callback_query
        await query.answer()
        
        chat_id = query.message.chat_id
        data = query.data
        
        if data.startswith("task_done_"):
            parts = data.split("_")
            list_name = parts[2]
            task_id = int(parts[3])
            
            if self.db.complete_task(chat_id, task_id, list_name):
                # После выполнения возвращаемся к списку задач
                await self.show_list_tasks_with_buttons(query, chat_id, list_name)
            else:
                await query.edit_message_text(
                    "❌ Ошибка при выполнении задачи",
                    reply_markup=self._create_main_menu_keyboard()
                )
        
        elif data.startswith("task_delete_"):
            parts = data.split("_")
            list_name = parts[2]
            task_id = int(parts[3])
            
            if self.db.delete_task(chat_id, task_id, list_name):
                # После удаления возвращаемся к списку задач
                await self.show_list_tasks_with_buttons(query, chat_id, list_name)
            else:
                await query.edit_message_text(
                    "❌ Ошибка при удалении задачи",
                    reply_markup=self._create_main_menu_keyboard()
                )
    
    async def show_main_menu(self, query):
        """Показывает главное меню"""
        await query.edit_message_text(
            "🤖 Главное меню To-Do бота\n\n"
            "Выберите действие:",
            reply_markup=self._create_main_menu_keyboard()
        )
    
    async def show_lists_with_buttons(self, query, chat_id):
        """Показывает списки с кнопками"""
        lists = self.db.get_lists(chat_id)
        
        if not lists:
            await query.edit_message_text(
                "📂 У вас пока нет списков!\n\n"
                "Создайте первый список:",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("➕ Создать список", callback_data="create_list"),
                    InlineKeyboardButton("🔙 Главное меню", callback_data="main_menu")
                ]])
            )
            return
        
        active_list = self.db.get_active_list(chat_id)
        response = "📂 Ваши списки:\n\n"
        
        for list_name in lists:
            tasks = self.db.get_tasks(chat_id, list_name)
            active_tasks = len([t for t in tasks if not t["completed"]])
            completed_tasks = len([t for t in tasks if t["completed"]])
            
            emoji = "🎯" if list_name == active_list else "📁"
            response += f"{emoji} {list_name} - ⏳{active_tasks}/✅{completed_tasks}\n"
        
        await query.edit_message_text(
            response,
            reply_markup=self._create_lists_keyboard(chat_id)
        )
    
    async def show_all_active_tasks_with_buttons(self, query, chat_id):
        """Показывает все активные задачи с кнопками"""
        lists = self.db.get_lists(chat_id)
        active_list = self.db.get_active_list(chat_id)
        
        if not lists:
            await query.edit_message_text(
                "📂 У вас пока нет списков дел!",
                reply_markup=self._create_main_menu_keyboard()
            )
            return
        
        response = "🚨 ВСЕ АКТИВНЫЕ ЗАДАЧИ:\n\n"
        total_active_tasks = 0
        
        for list_name in lists:
            tasks = self.db.get_tasks(chat_id, list_name)
            active_tasks = [t for t in tasks if not t["completed"]]
            
            if active_tasks:
                active_marker = " 👈 АКТИВНЫЙ" if list_name == active_list else ""
                response += f"📋 {list_name.upper()} ({len(active_tasks)} задач){active_marker}:\n"
                
                for task in active_tasks:
                    response += f"  #{task['id']} - {task['text']}\n"
                
                response += "\n"
                total_active_tasks += len(active_tasks)
        
        if total_active_tasks == 0:
            response = "🎉 Ура! Все задачи выполнены! Отдыхай!"
            await query.edit_message_text(
                response,
                reply_markup=self._create_main_menu_keyboard()
            )
            return
        
        response += f"\n📊 ВСЕГО АКТИВНЫХ ЗАДАЧ: {total_active_tasks}"
        
        # Добавляем кнопки под всеми задачами
        keyboard = [
            [InlineKeyboardButton("📂 Управление списками", callback_data="show_lists")],
            [InlineKeyboardButton("🔙 Главное меню", callback_data="main_menu")]
        ]
        
        await query.edit_message_text(
            response,
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    async def show_active_list_with_buttons(self, query, chat_id):
        """Показывает активный список с кнопками"""
        active_list = self.db.get_active_list(chat_id)
        
        if active_list is None:
            await query.edit_message_text(
                "❌ Активный список не выбран!\n\n"
                "Выберите список:",
                reply_markup=self._create_lists_keyboard(chat_id)
            )
            return
        
        await self.show_list_tasks_with_buttons(query, chat_id, active_list)
    
    async def show_list_tasks_with_buttons(self, query, chat_id, list_name):
        """Показывает задачи конкретного списка с кнопками"""
        tasks = self.db.get_tasks(chat_id, list_name)
        active_tasks = [t for t in tasks if not t["completed"]]
        completed_tasks = [t for t in tasks if t["completed"]]
        
        response = f"📋 СПИСОК: {list_name.upper()}\n\n"
        
        if active_tasks:
            response += f"🔹 АКТИВНЫЕ ЗАДАЧИ ({len(active_tasks)}):\n"
        else:
            response += "🔹 Активных задач нет\n\n"
        
        if completed_tasks:
            response += f"\n✅ ВЫПОЛНЕННЫЕ ({len(completed_tasks)}):\n"
            for task in completed_tasks:
                response += f"  #{task['id']} - {task['text']}\n"
        
        # Если нет задач вообще
        if not active_tasks and not completed_tasks:
            response += "\n💡 Используйте /add [задача] чтобы добавить первую задачу"
        
        await query.edit_message_text(
            response,
            reply_markup=self._create_tasks_keyboard(chat_id, list_name)
        )
    
    async def show_help_with_buttons(self, query):
        """Показывает помощь с кнопками"""
        help_text = """
📋 To-Do Bot с кнопками!

Основные возможности:
• Создание нескольких списков
• Просмотр всех задач сразу
• Удобное управление через кнопки
• Ни одна задача не забудется! 🚨

Команды тоже работают:
/add [задача] - добавить задачу
/list - показать активный список
/all - все активные задачи
/lists - все списки

Но теперь можно просто нажимать кнопки! 😊
        """
        await query.edit_message_text(
            help_text,
            reply_markup=self._create_main_menu_keyboard()
        )
    
    # КОМАНДЫ
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        welcome_text = """
🤖 Добро пожаловать в To-Do бот с кнопками!

Теперь управлять задачами стало проще - используйте кнопки ниже! 👇

Основные возможности:
• 📂 Несколько списков задач
• 🚨 Всегда видно ВСЕ активные задачи
• ✅ Удобное выполнение задач в один клик
• 🗑️ Быстрое удаление

Команды тоже работают, но попробуйте кнопки - это удобнее! 😊
        """
        await update.message.reply_text(
            welcome_text,
            reply_markup=self._create_main_menu_keyboard()
        )
    
    async def help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(
            "📋 Выберите действие:",
            reply_markup=self._create_main_menu_keyboard()
        )
    
    async def show_lists(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        chat_id = update.effective_chat.id
        lists = self.db.get_lists(chat_id)
        
        if not lists:
            await update.message.reply_text(
                "📂 У вас пока нет списков!",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("➕ Создать список", callback_data="create_list"),
                    InlineKeyboardButton("🔙 Главное меню", callback_data="main_menu")
                ]])
            )
            return
        
        await update.message.reply_text(
            "📂 Ваши списки:",
            reply_markup=self._create_lists_keyboard(chat_id)
        )
    
    async def show_all_active_tasks(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        chat_id = update.effective_chat.id
        
        # Создаем mock объект для имитации query
        class MockQuery:
            def __init__(self, message):
                self.message = message
            async def edit_message_text(self, text, reply_markup=None):
                await self.message.reply_text(text, reply_markup=reply_markup)
            async def answer(self):
                pass
        
        mock_query = MockQuery(update.message)
        await self.show_all_active_tasks_with_buttons(mock_query, chat_id)
    
    async def use_list(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not context.args:
            await update.message.reply_text("❌ Использование: /uselist [название списка]")
            return
        
        list_name = " ".join(context.args).strip().lower()
        chat_id = update.effective_chat.id
        
        if self.db.set_active_list(chat_id, list_name):
            await update.message.reply_text(
                f"✅ Теперь активный список: '{list_name}'",
                reply_markup=self._create_main_menu_keyboard()
            )
        else:
            await update.message.reply_text(f"❌ Список '{list_name}' не найден!")
    
    async def list_tasks(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        chat_id = update.effective_chat.id
        active_list = self.db.get_active_list(chat_id)
        
        if active_list is None:
            await update.message.reply_text(
                "❌ Активный список не выбран!",
                reply_markup=self._create_lists_keyboard(chat_id)
            )
            return
        
        # Создаем mock объект для имитации query
        class MockQuery:
            def __init__(self, message):
                self.message = message
            async def edit_message_text(self, text, reply_markup=None):
                await self.message.reply_text(text, reply_markup=reply_markup)
            async def answer(self):
                pass
        
        mock_query = MockQuery(update.message)
        await self.show_list_tasks_with_buttons(mock_query, chat_id, active_list)
    
    async def create_list(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not context.args:
            await update.message.reply_text(
                "Введите название нового списка:\n\nПример: `работа`",
                parse_mode='Markdown',
                reply_markup=self._create_simple_back_keyboard()
            )
            return
        
        list_name = " ".join(context.args).strip().lower()
        chat_id = update.effective_chat.id
        
        if self.db.create_list(chat_id, list_name):
            await update.message.reply_text(
                f"✅ Список '{list_name}' создан!",
                reply_markup=self._create_main_menu_keyboard()
            )
        else:
            await update.message.reply_text(f"❌ Список '{list_name}' уже существует!")
    
    async def add_task(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not context.args:
            await update.message.reply_text("❌ Использование: /add [текст задачи]")
            return
        
        task_text = " ".join(context.args)
        chat_id = update.effective_chat.id
        active_list = self.db.get_active_list(chat_id)
        
        if active_list is None:
            await update.message.reply_text(
                "❌ Сначала создайте или выберите список!",
                reply_markup=self._create_main_menu_keyboard()
            )
            return
        
        task_id = self.db.add_task(chat_id, task_text, active_list)
        
        if task_id == -1:
            await update.message.reply_text("❌ Ошибка: список не найден!")
        else:
            await update.message.reply_text(
                f"✅ Задача #{task_id} добавлена в список '{active_list}': {task_text}",
                reply_markup=self._create_main_menu_keyboard()
            )
    
    async def complete_task(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not context.args or not context.args[0].isdigit():
            await update.message.reply_text("❌ Использование: /done [номер задачи]")
            return
        
        task_id = int(context.args[0])
        chat_id = update.effective_chat.id
        active_list = self.db.get_active_list(chat_id)
        
        if active_list is None:
            await update.message.reply_text("❌ Сначала выберите список: /uselist [название]")
            return
        
        if self.db.complete_task(chat_id, task_id, active_list):
            await update.message.reply_text(
                f"✅ Задача #{task_id} выполнена!",
                reply_markup=self._create_main_menu_keyboard()
            )
        else:
            await update.message.reply_text(f"❌ Задача #{task_id} не найдена!")
    
    async def delete_task(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not context.args or not context.args[0].isdigit():
            await update.message.reply_text("❌ Использование: /delete [номер задачи]")
            return
        
        task_id = int(context.args[0])
        chat_id = update.effective_chat.id
        active_list = self.db.get_active_list(chat_id)
        
        if active_list is None:
            await update.message.reply_text("❌ Сначала выберите список: /uselist [название]")
            return
        
        if self.db.delete_task(chat_id, task_id, active_list):
            await update.message.reply_text(
                f"🗑️ Задача #{task_id} удалена!",
                reply_markup=self._create_main_menu_keyboard()
            )
        else:
            await update.message.reply_text(f"❌ Задача #{task_id} не найдена!")
    
    async def delete_list(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not context.args:
            await update.message.reply_text("❌ Использование: /dellist [название списка]")
            return
        
        list_name = " ".join(context.args).strip().lower()
        chat_id = update.effective_chat.id
        
        if self.db.delete_list(chat_id, list_name):
            await update.message.reply_text(
                f"🗑️ Список '{list_name}' удален!",
                reply_markup=self._create_main_menu_keyboard()
            )
        else:
            await update.message.reply_text(f"❌ Список '{list_name}' не найден!")

    def run(self):
        self.application.run_polling()

if __name__ == "__main__":
    bot = TodoBot(config.TOKEN)
    bot.run()