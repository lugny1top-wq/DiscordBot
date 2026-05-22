import discord
from discord.ext import commands
import time
import asyncio

intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True
intents.members = True


# --- ИНТЕРФЕЙС ПРАВИЛ (Теперь постоянный) ---
class RulesView(discord.ui.View):
    def __init__(self):
        # timeout=None делает кнопку бессрочной
        super().__init__(timeout=None)

    # custom_id КРИТИЧЕСКИ важен. Discord запоминает кнопку именно по этому ID
    @discord.ui.button(label="Принять правила", style=discord.ButtonStyle.green, custom_id="accept_rules_btn")
    async def accept_rules(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        role = discord.utils.get(guild.roles, name="Игрок")

        if role:
            if role in interaction.user.roles:
                await interaction.response.send_message("Вы уже приняли правила!", ephemeral=True)
            else:
                await interaction.user.add_roles(role)
                await interaction.response.send_message(
                    "🎉 Вы успешно приняли правила! Все каналы сервера теперь открыты для вас.", ephemeral=True)
        else:
            await interaction.response.send_message(
                "Ошибка: Роль 'Игрок' не найдена. Пересоздайте сервер через !build.", ephemeral=True)


class MyBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents)

    # Этот метод срабатывает ОДИН РАЗ при запуске бота
    async def setup_hook(self):
        # Регистрируем вьюху для кнопок, чтобы она подгружалась даже после перезапуска скрипта
        self.add_view(RulesView())


bot = MyBot()
anti_flood_cache = {}


@bot.event
async def on_ready():
    print(f"Бот {bot.user.name} успешно запущен и готов к работе!")


# --- ПРИВЕТСТВИЕ ИГРОКОВ (Исправленное упоминание) ---
@bot.event
async def on_member_join(member):
    guild = member.guild
    welcome_channel = discord.utils.get(guild.text_channels, name="👋・добро-пожаловать")
    rules_channel = discord.utils.get(guild.text_channels, name="📜・правила")

    if welcome_channel:
        # Корректное упоминание канала (вместо <#rules> будет синяя ссылка)
        rules_mention = rules_channel.mention if rules_channel else "«правила»"

        embed = discord.Embed(
            title="Новый участник!",
            description=f"🎉 {member.mention} заглянул к нам! Пройди верификацию в канале {rules_mention}, чтобы открыть весь сервер!",
            color=discord.Color.green()
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        await welcome_channel.send(embed=embed)


# --- ГЛАВНАЯ КОМАНДА СБОРКИ ---
@bot.command(name="build")
@commands.has_permissions(administrator=True)
async def build_server(ctx):
    guild = ctx.guild
    await ctx.send("🧹 Полная зачистка и создание приватной структуры сервера...")

    # Тотальная очистка старого мусора
    for channel in guild.channels:
        if channel.id != ctx.channel.id:
            try:
                await channel.delete()
            except:
                pass

    for role in guild.roles:
        if role.name != "@everyone" and not role.managed and role < guild.me.top_role:
            try:
                await role.delete()
            except:
                pass

    # Создание ролей
    roles_setup = {
        "Владелец": {"color": discord.Color.red(), "perms": discord.Permissions(administrator=True), "hoist": True},
        "Модератор": {"color": discord.Color.blue(),
                      "perms": discord.Permissions(manage_messages=True, kick_members=True, ban_members=True,
                                                   mute_members=True), "hoist": True},
        "Игрок": {"color": discord.Color.green(),
                  "perms": discord.Permissions(send_messages=True, read_messages=True, connect=True, speak=True),
                  "hoist": True}
    }

    created_roles = {}
    for role_name, data in roles_setup.items():
        role = await guild.create_role(name=role_name, color=data["color"], permissions=data["perms"],
                                       hoist=data["hoist"])
        created_roles[role_name] = role

    try:
        await ctx.author.add_roles(created_roles["Владелец"])
    except:
        pass

    # Настройка приватности
    hidden_overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        created_roles["Игрок"]: discord.PermissionOverwrite(view_channel=True),
        created_roles["Модератор"]: discord.PermissionOverwrite(view_channel=True, manage_messages=True),
        created_roles["Владелец"]: discord.PermissionOverwrite(view_channel=True)
    }

    rules_overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=True, send_messages=False),
        created_roles["Игрок"]: discord.PermissionOverwrite(view_channel=True, send_messages=False),
        created_roles["Модератор"]: discord.PermissionOverwrite(view_channel=True, send_messages=True),
        created_roles["Владелец"]: discord.PermissionOverwrite(view_channel=True, send_messages=True)
    }

    # КАТЕГОРИЯ: ИНФОРМАЦИЯ
    info_category = await guild.create_category("📌 ИНФОРМАЦИЯ")
    rules_channel = await info_category.create_text_channel("📜・правила", overwrites=rules_overwrites)
    await info_category.create_text_channel("👋・добро-пожаловать", overwrites=hidden_overwrites)
    await info_category.create_text_channel("📰・новости", overwrites=hidden_overwrites)
    await info_category.create_text_channel("📢・анонсы", overwrites=hidden_overwrites)

    embed_rules = discord.Embed(
        title="🛡️ Верификация на сервере",
        description="Чтобы получить доступ ко всем чатам, игровым категориям и голосовым каналам R.E.P.O, ознакомьтесь с правилами и нажмите кнопку ниже.\n\n"
                    "**Краткие правила:**\n"
                    "1. Запрещен жесткий спам, флуд и реклама.\n"
                    "2. Уважайте тиммейтов в катках.\n"
                    "3. За нарушение модерация выдает мут/бан.",
        color=discord.Color.red()
    )
    # Отправляем правила с НАШЕЙ бессрочной кнопкой
    await rules_channel.send(embed=embed_rules, view=RulesView())

    # КАТЕГОРИЯ: ОСНОВНОЕ
    main_category = await guild.create_category("💬 ОСНОВНОЕ ОБЩЕНИЕ", overwrites=hidden_overwrites)
    main_chat = await main_category.create_text_channel("💬・главный-чат", slowmode_delay=5)
    await main_category.create_text_channel("🤖・команды-ботов", slowmode_delay=2)
    await main_category.create_forum("❓・общение-и-вопросы", topic="Создавайте темы для обсуждения")
    await main_category.create_voice_channel("🔊 Общая комната")
    await main_category.create_voice_channel("💤 AFK")

    # КАТЕГОРИЯ: R.E.P.O
    repo_category = await guild.create_category("🎮 R.E.P.O - Игра", overwrites=hidden_overwrites)
    await repo_category.create_text_channel("💬・repo-чатик", slowmode_delay=3)

    voice_channels = {"2x2": 4, "3x3": 6, "4x4": 8, "5x5": 10, "100x100": 99}
    for vc_name, limit in voice_channels.items():
        await repo_category.create_voice_channel(name=f"🔊 {vc_name}", user_limit=limit)

    await main_chat.send(
        f"🎯 {ctx.author.mention}, сервер успешно перестроен!\n• Медленный режим включен.\n• Система верификации работает стабильно.")
    try:
        await ctx.channel.delete()
    except:
        pass


# --- АНТИФЛУД ---
@bot.event
async def on_message(message):
    if message.author.bot:
        return

    author_id = message.author.id
    current_time = time.time()

    if author_id not in anti_flood_cache:
        anti_flood_cache[author_id] = []

    anti_flood_cache[author_id] = [t for t in anti_flood_cache[author_id] if current_time - t < 5]
    anti_flood_cache[author_id].append(current_time)

    if len(anti_flood_cache[author_id]) > 5:
        try:
            await message.delete()
            warning = await message.channel.send(f"⚠️ {message.author.mention}, не флуди!")
            await asyncio.sleep(3)
            await warning.delete()
        except:
            pass
        return

    await bot.process_commands(message)


# ВСТАВЬ СВОЙ ТОКЕН СЮДА
bot.run("MTUwNzA0ODM5ODY5ODcwOTEyNQ.Gej_wp.I3YiCfAngoSKGsQ2LG_Ej_eh6ooKy6__1uwc9Y")
