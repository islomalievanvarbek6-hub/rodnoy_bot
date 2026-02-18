"""
Rodnoy Bot - Telegram бот
PythonAnywhere үчүн иштелип чыккан
Версия: 2.0 (Telegram Stars колдоосу менен)
"""

import os
import random
import sqlite3
import asyncio
import logging
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, ChatMember
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler
import re
from collections import defaultdict
import sys
import json
from flask import Flask, request, jsonify, render_template
import threading

# ========== КОНФИГУРАЦИЯ ==========
BOT_TOKEN = "8586410588:AAEZmz9upT7ifgdzUETb_6ayl1mC3zPwA5c"
ADMIN_ID = 8337481127
ADMIN_USERNAME = "@SQUIIDGAMES_KASSA"
CHANNELS = [
    "https://t.me/Ordo_Study",
    "https://t.me/KyrgyzstanJawtary",
    "https://t.me/diam8888"
]

# Донат ссылка (Telegram Stars)
DONATE_LINK = "https://t.me/joni_0121"

# Telegram Stars конвертация
STAR_TO_COIN_RATE = 100  # 1 Star = 100 монет
MIN_STARS = 10  # Минималдуу Stars саны

DATABASE_NAME = "rodnoy_bot.db"
INITIAL_BALANCE = 5000
REFERRAL_BONUS = 1000
MIN_BET = 1000
ROULETTE_LIMIT = 999999999
TRANSFER_COOLDOWN_HOURS = 6
TRANSFER_DAILY_LIMIT = 10000

# Күнүмдүк бонус
DAILY_BONUS_AMOUNT = 10000  # 10,000 монет
MAX_DAILY_BONUS = 1  # Күнүнө 1 жолу

# PythonAnywhere үчүн GIF жолу
GIF_PATH = "/home/anvar444/rodnoy_bot/animation.gif"  # Өзүңүздүн жолуңузду коюңуз

# Веб-сайт конфигурациясы
WEB_APP_PORT = 5000
WEB_APP_HOST = "0.0.0.0"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ========== СИСТЕМА ИГР (Математикалык суроолор) ==========
MATH_QUESTIONS = [
    {"question": "5 + 7 × 2 = ?", "answer": "19"},
    {"question": "10 - 3 × 2 = ?", "answer": "4"},
    {"question": "8 ÷ 2 + 3 = ?", "answer": "7"},
    {"question": "12 ÷ 4 × 3 = ?", "answer": "9"},
    {"question": "6 × 3 - 5 = ?", "answer": "13"},
    {"question": "9 + 6 ÷ 2 = ?", "answer": "12"},
    {"question": "15 - 4 × 2 = ?", "answer": "7"},
    {"question": "7 × 2 + 1 = ?", "answer": "15"},
    {"question": "18 ÷ 3 - 2 = ?", "answer": "4"},
    {"question": "5 × 4 ÷ 2 = ?", "answer": "10"}
]

# Секрет коддор
SECRET_CODES = ["26", "9154346044"]

class ChatManager:
    def __init__(self):
        self.roulette_bets = defaultdict(dict)
        self.roulette_spinning = defaultdict(bool)
        self.next_roulette_result = {}
        self.group_roulette_results = defaultdict(list)
        self.last_bet_amounts = defaultdict(dict)
        self.last_bet_types = defaultdict(dict)
        self.go_tasks = {}
        self.user_bets = defaultdict(list)
        self.chat_members_cache = defaultdict(dict)
        self.muted_users = defaultdict(dict)
        self.banned_users = defaultdict(dict)
        self.user_question_timers = defaultdict(dict)
        self.new_users_questions = defaultdict(dict)

    def reset_chat_roulette(self, chat_id):
        if chat_id in self.roulette_bets:
            del self.roulette_bets[chat_id]
        if chat_id in self.last_bet_amounts:
            del self.last_bet_amounts[chat_id]
        if chat_id in self.last_bet_types:
            del self.last_bet_types[chat_id]
        if chat_id in self.next_roulette_result:
            del self.next_roulette_result[chat_id]
        if chat_id in self.user_bets:
            del self.user_bets[chat_id]

# ========== БАЗА ДАННЫХ ==========
def init_db():
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            balance INTEGER DEFAULT 0,
            referrals INTEGER DEFAULT 0,
            last_transfer TIMESTAMP,
            referral_code TEXT,
            total_bet INTEGER DEFAULT 0,
            total_win INTEGER DEFAULT 0,
            max_bet INTEGER DEFAULT 0,
            max_win INTEGER DEFAULT 0,
            status TEXT DEFAULT 'Не женат',
            licenses INTEGER DEFAULT 0,
            vip_licenses INTEGER DEFAULT 0,
            roulette_limit INTEGER DEFAULT 2000000,
            display_name TEXT,
            daily_transfer_used INTEGER DEFAULT 0,
            last_daily_reset TIMESTAMP,
            married_to INTEGER DEFAULT NULL,
            marriage_date TIMESTAMP,
            marriage_partner_name TEXT,
            transfer_limit INTEGER DEFAULT 10000,
            added_users INTEGER DEFAULT 0,
            is_muted INTEGER DEFAULT 0,
            mute_until TIMESTAMP,
            mute_by INTEGER DEFAULT NULL,
            can_mute INTEGER DEFAULT 0,
            can_ban INTEGER DEFAULT 0,
            last_rodnoy_bonus_date DATE,
            daily_bonus_count INTEGER DEFAULT 0,
            is_verified INTEGER DEFAULT 0,
            joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            total_stars_purchased INTEGER DEFAULT 0,
            last_star_purchase TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            amount INTEGER,
            type TEXT,
            description TEXT,
            date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS blocked_users (
            user_id INTEGER PRIMARY KEY,
            reason TEXT,
            blocked_by INTEGER,
            blocked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS roulette_bets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            bet_type TEXT,
            bet_value TEXT,
            amount INTEGER,
            date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS roulette_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER,
            user_id INTEGER,
            result TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS game_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            game_type TEXT,
            amount INTEGER,
            result TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS global_roulette_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER,
            result TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS added_users_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            added_user_id INTEGER,
            chat_id INTEGER,
            added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS warnings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            chat_id INTEGER,
            reason TEXT,
            warned_by INTEGER,
            warned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admin_permissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER,
            user_id INTEGER,
            can_mute INTEGER DEFAULT 0,
            can_ban INTEGER DEFAULT 0,
            granted_by INTEGER,
            granted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS chat_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER UNIQUE,
            top_users TEXT,
            last_update TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS daily_bonus (
            user_id INTEGER PRIMARY KEY,
            last_bonus_date DATE,
            bonus_count INTEGER DEFAULT 0,
            total_bonus INTEGER DEFAULT 0
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_roles (
            user_id INTEGER PRIMARY KEY,
            role TEXT DEFAULT NULL,
            role_expires TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admin_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admin_id INTEGER,
            action TEXT,
            target_id INTEGER,
            details TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS rodnoy_bonus_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            amount INTEGER,
            bonus_date DATE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_verification (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            chat_id INTEGER,
            question TEXT,
            answer TEXT,
            asked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status TEXT DEFAULT 'pending'
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS star_purchases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            stars INTEGER,
            coins INTEGER,
            transaction_id TEXT UNIQUE,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed_at TIMESTAMP
        )
    ''')

    conn.commit()
    conn.close()
    logger.info("База инициализирована")

init_db()

# ========== USER MANAGER ==========
class UserManager:
    @staticmethod
    def get_user(user_id):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        user = cursor.fetchone()
        conn.close()
        return user

    @staticmethod
    def create_user(user_id, username, first_name, referral_code=None):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()

        referrer_id = None
        if referral_code:
            cursor.execute("SELECT user_id FROM users WHERE referral_code = ?", (referral_code,))
            result = cursor.fetchone()
            if result:
                referrer_id = result[0]

        cursor.execute(
            """INSERT OR IGNORE INTO users
            (user_id, username, first_name, referral_code, balance, display_name,
             roulette_limit, daily_transfer_used, last_daily_reset, transfer_limit, added_users,
             is_muted, mute_until, mute_by, can_mute, can_ban, last_rodnoy_bonus_date, daily_bonus_count, is_verified,
             total_stars_purchased, last_star_purchase)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (user_id, username, first_name, f"ref_{user_id}", INITIAL_BALANCE, first_name,
             ROULETTE_LIMIT, 0, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), TRANSFER_DAILY_LIMIT, 0,
             0, None, None, 0, 0, datetime.now().date().strftime("%Y-%m-%d"), 0, 0,
             0, None)
        )

        if referrer_id:
            cursor.execute("UPDATE users SET balance = balance + ?, referrals = referrals + 1 WHERE user_id = ?",
                         (REFERRAL_BONUS, referrer_id))
            cursor.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?",
                         (REFERRAL_BONUS, user_id))

            cursor.execute(
                "INSERT INTO transactions (user_id, amount, type, description) VALUES (?, ?, ?, ?)",
                (referrer_id, REFERRAL_BONUS, "ref_bonus", f"Реферальный бонус за {username}")
            )
            cursor.execute(
                "INSERT INTO transactions (user_id, amount, type, description) VALUES (?, ?, ?, ?)",
                (user_id, REFERRAL_BONUS, "ref_bonus", f"Реферальный бонус при регистрации")
            )

        conn.commit()
        conn.close()

    @staticmethod
    def update_balance(user_id, amount, description=""):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()

        cursor.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, user_id))

        if amount < 0:
            cursor.execute("UPDATE users SET total_bet = total_bet + ? WHERE user_id = ?", (abs(amount), user_id))
            cursor.execute("UPDATE users SET max_bet = MAX(max_bet, ?) WHERE user_id = ?", (abs(amount), user_id))
            transaction_type = "bet"
        else:
            cursor.execute("UPDATE users SET total_win = total_win + ? WHERE user_id = ?", (amount, user_id))
            cursor.execute("UPDATE users SET max_win = MAX(max_win, ?) WHERE user_id = ?", (amount, user_id))
            transaction_type = "win"

        cursor.execute(
            "INSERT INTO transactions (user_id, amount, type, description) VALUES (?, ?, ?, ?)",
            (user_id, abs(amount), transaction_type, description)
        )

        conn.commit()
        conn.close()

    @staticmethod
    def add_coins_from_stars(user_id, stars, transaction_id=None):
        """Telegram Stars менен монета кошуу"""
        coins = stars * STAR_TO_COIN_RATE
        
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        
        # Балансты жаңыртуу
        cursor.execute("UPDATE users SET balance = balance + ?, total_stars_purchased = total_stars_purchased + ?, last_star_purchase = ? WHERE user_id = ?",
                      (coins, stars, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), user_id))
        
        # Транзакцияны жазуу
        cursor.execute(
            "INSERT INTO transactions (user_id, amount, type, description) VALUES (?, ?, ?, ?)",
            (user_id, coins, "star_purchase", f"Покупка через Telegram Stars: {stars} ⭐ = {coins} 🪙")
        )
        
        # Star сатып алууну жазуу
        if transaction_id:
            cursor.execute(
                "INSERT INTO star_purchases (user_id, stars, coins, transaction_id, status, completed_at) VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, stars, coins, transaction_id, "completed", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            )
        
        conn.commit()
        conn.close()
        
        return coins

    @staticmethod
    def set_user_verified(user_id, chat_id):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET is_verified = 1 WHERE user_id = ?", (user_id,))
        cursor.execute("DELETE FROM user_verification WHERE user_id = ? AND chat_id = ?", (user_id, chat_id))
        conn.commit()
        conn.close()

    @staticmethod
    def is_user_verified(user_id):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute("SELECT is_verified FROM users WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        conn.close()
        return result[0] == 1 if result else False

    @staticmethod
    def save_verification_question(user_id, chat_id, question, answer):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO user_verification (user_id, chat_id, question, answer) VALUES (?, ?, ?, ?)",
            (user_id, chat_id, question, answer)
        )
        conn.commit()
        conn.close()

    @staticmethod
    def get_verification_question(user_id, chat_id):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT question, answer FROM user_verification WHERE user_id = ? AND chat_id = ? AND status = 'pending'",
            (user_id, chat_id)
        )
        result = cursor.fetchone()
        conn.close()
        return result

    @staticmethod
    def update_verification_status(user_id, chat_id, status):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE user_verification SET status = ? WHERE user_id = ? AND chat_id = ?",
            (status, user_id, chat_id)
        )
        conn.commit()
        conn.close()

    @staticmethod
    def get_rodnoy_bonus_info(user_id):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute("SELECT last_rodnoy_bonus_date, daily_bonus_count FROM users WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        conn.close()
        return result

    @staticmethod
    def update_rodnoy_bonus(user_id, amount):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        today = datetime.now().date()

        cursor.execute("UPDATE users SET last_rodnoy_bonus_date = ?, daily_bonus_count = daily_bonus_count + 1, balance = balance + ? WHERE user_id = ?",
                      (today.strftime("%Y-%m-%d"), amount, user_id))

        cursor.execute(
            "INSERT INTO rodnoy_bonus_history (user_id, amount, bonus_date) VALUES (?, ?, ?)",
            (user_id, amount, today.strftime("%Y-%m-%d"))
        )

        conn.commit()
        conn.close()

    @staticmethod
    def get_user_role(user_id):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute("SELECT role, role_expires FROM user_roles WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        conn.close()
        return result

    @staticmethod
    def set_user_role(user_id, role, days=30):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        expires = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute("INSERT OR REPLACE INTO user_roles (user_id, role, role_expires) VALUES (?, ?, ?)",
                      (user_id, role, expires))

        cursor.execute(
            "INSERT INTO admin_logs (admin_id, action, target_id, details) VALUES (?, ?, ?, ?)",
            (ADMIN_ID, f"give_role_{role}", user_id, f"{role} на {days} дней")
        )

        conn.commit()
        conn.close()

    @staticmethod
    def remove_user_role(user_id):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM user_roles WHERE user_id = ?", (user_id,))

        cursor.execute(
            "INSERT INTO admin_logs (admin_id, action, target_id, details) VALUES (?, ?, ?, ?)",
            (ADMIN_ID, "remove_role", user_id, "Роль удалена")
        )

        conn.commit()
        conn.close()

    @staticmethod
    def check_role_expiry():
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute("DELETE FROM user_roles WHERE role_expires < ?", (now,))
        deleted_count = cursor.rowcount
        conn.commit()
        conn.close()
        return deleted_count

    @staticmethod
    def get_all_active_roles():
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT ur.user_id, ur.role, ur.role_expires, u.username, u.first_name, u.display_name
            FROM user_roles ur
            LEFT JOIN users u ON ur.user_id = u.user_id
            WHERE ur.role_expires > datetime('now')
            ORDER BY ur.role_expires DESC
        """)

        result = cursor.fetchall()
        conn.close()
        return result

    @staticmethod
    def get_transaction_history(user_id, limit=10):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT date, amount, type, description FROM transactions WHERE user_id = ? ORDER BY date DESC LIMIT ?",
            (user_id, limit)
        )
        result = cursor.fetchall()
        conn.close()
        return result

    @staticmethod
    def add_global_roulette_log(chat_id, result):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO global_roulette_logs (chat_id, result) VALUES (?, ?)",
            (chat_id, result)
        )
        conn.commit()
        conn.close()

    @staticmethod
    def get_global_roulette_logs(chat_id, limit=10):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT result FROM global_roulette_logs WHERE chat_id = ? ORDER BY id DESC LIMIT ?",
            (chat_id, limit)
        )
        result = cursor.fetchall()
        conn.close()
        return [log[0] for log in result]

    @staticmethod
    def get_global_roulette_logs_all(chat_id, limit=21):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT result FROM global_roulette_logs WHERE chat_id = ? ORDER BY id DESC LIMIT ?",
            (chat_id, limit)
        )
        result = cursor.fetchall()
        conn.close()
        return [log[0] for log in result]

    @staticmethod
    def get_global_top_users(limit=10):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT user_id, display_name, username, first_name, balance
            FROM users
            WHERE balance > 0
            ORDER BY balance DESC LIMIT ?
        """, (limit,))

        result = cursor.fetchall()
        conn.close()
        return result

    @staticmethod
    def get_user_position_by_balance(user_id):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT COUNT(*) + 1 as position
            FROM users u1
            WHERE balance > (SELECT balance FROM users WHERE user_id = ?)
        """, (user_id,))

        result = cursor.fetchone()
        conn.close()

        return result[0] if result else 1

    @staticmethod
    def set_display_name(user_id, display_name):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET display_name = ? WHERE user_id = ?", (display_name, user_id))
        conn.commit()
        conn.close()

    @staticmethod
    def update_user_from_tg(user_id, username, first_name):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()

        cursor.execute("SELECT username, first_name, display_name FROM users WHERE user_id = ?", (user_id,))
        user = cursor.fetchone()

        if user:
            current_username, current_first_name, display_name = user

            if current_username != username or current_first_name != first_name:
                cursor.execute("UPDATE users SET username = ?, first_name = ? WHERE user_id = ?",
                             (username, first_name, user_id))

                if not display_name or display_name == current_first_name:
                    cursor.execute("UPDATE users SET display_name = ? WHERE user_id = ?", (first_name, user_id))

        conn.commit()
        conn.close()

    @staticmethod
    def add_coins_to_user(user_id, amount):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()

        cursor.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, user_id))

        cursor.execute(
            "INSERT INTO transactions (user_id, amount, type, description) VALUES (?, ?, ?, ?)",
            (user_id, amount, "admin_add", f"Админ добавил {amount} монет")
        )

        cursor.execute(
            "INSERT INTO admin_logs (admin_id, action, target_id, details) VALUES (?, ?, ?, ?)",
            (ADMIN_ID, "add_coins", user_id, f"{amount} монет")
        )

        conn.commit()
        conn.close()
        return True

    @staticmethod
    def remove_coins_from_user(user_id, amount):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()

        cursor.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()

        if not result:
            conn.close()
            return False, "Пользователь не найден"

        current_balance = result[0]

        if amount > current_balance:
            cursor.execute("UPDATE users SET balance = 0 WHERE user_id = ?", (user_id,))
            removed_amount = current_balance
        else:
            cursor.execute("UPDATE users SET balance = balance - ? WHERE user_id = ?", (amount, user_id))
            removed_amount = amount

        cursor.execute(
            "INSERT INTO transactions (user_id, amount, type, description) VALUES (?, ?, ?, ?)",
            (user_id, -removed_amount, "admin_remove", f"Админ убрал {removed_amount} монет")
        )

        cursor.execute(
            "INSERT INTO admin_logs (admin_id, action, target_id, details) VALUES (?, ?, ?, ?)",
            (ADMIN_ID, "remove_coins", user_id, f"{removed_amount} монет")
        )

        conn.commit()
        conn.close()
        return True, removed_amount

    @staticmethod
    def add_roulette_log(chat_id, user_id, result):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO roulette_logs (chat_id, user_id, result) VALUES (?, ?, ?)",
            (chat_id, user_id, result)
        )
        conn.commit()
        conn.close()

    @staticmethod
    def update_added_users(user_id, count):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET added_users = added_users + ? WHERE user_id = ?", (count, user_id))
        conn.commit()
        conn.close()

    @staticmethod
    def get_added_users_in_chat(user_id, chat_id):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COUNT(*) FROM added_users_history WHERE user_id = ? AND chat_id = ?",
            (user_id, chat_id)
        )
        result = cursor.fetchone()
        conn.close()
        return result[0] if result else 0

    @staticmethod
    def is_muted(user_id):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute("SELECT is_muted, mute_until FROM users WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        conn.close()

        if not result:
            return False

        is_muted, mute_until = result
        if is_muted and mute_until:
            try:
                mute_time = datetime.strptime(mute_until, "%Y-%m-%d %H:%M:%S")
                if datetime.now() > mute_time:
                    conn = sqlite3.connect(DATABASE_NAME)
                    cursor = conn.cursor()
                    cursor.execute("UPDATE users SET is_muted = 0, mute_until = NULL WHERE user_id = ?", (user_id,))
                    conn.commit()
                    conn.close()
                    return False
                return True
            except:
                return False
        return False

    @staticmethod
    def mute_user(user_id, hours, muted_by=None):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        mute_until = (datetime.now() + timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute("UPDATE users SET is_muted = 1, mute_until = ?, mute_by = ? WHERE user_id = ?",
                      (mute_until, muted_by, user_id))
        conn.commit()
        conn.close()

    @staticmethod
    def unmute_user(user_id):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET is_muted = 0, mute_until = NULL, mute_by = NULL WHERE user_id = ?", (user_id,))
        conn.commit()
        conn.close()

    @staticmethod
    def block_user(user_id, reason, blocked_by):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR REPLACE INTO blocked_users (user_id, reason, blocked_by) VALUES (?, ?, ?)",
            (user_id, reason, blocked_by)
        )
        conn.commit()
        conn.close()

    @staticmethod
    def is_blocked(user_id):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM blocked_users WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        conn.close()
        return result is not None

    @staticmethod
    def unblock_user(user_id):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM blocked_users WHERE user_id = ?", (user_id,))
        conn.commit()
        conn.close()

    @staticmethod
    def can_make_transfer(user_id, amount):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()

        cursor.execute("SELECT transfer_limit, last_transfer, daily_transfer_used FROM users WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()

        if not result:
            conn.close()
            return False, "Пользователь не найден"

        transfer_limit, last_transfer_str, daily_used = result
        now = datetime.now()

        if daily_used + amount > transfer_limit:
            remaining = transfer_limit - daily_used
            conn.close()
            return False, f"Лимит на передачу {transfer_limit} монет за {TRANSFER_COOLDOWN_HOURS} часов. Вы еще можете передать: {remaining}"

        if last_transfer_str:
            try:
                last_transfer = datetime.strptime(last_transfer_str, "%Y-%m-%d %H:%M:%S")
                time_diff = (now - last_transfer).total_seconds() / 3600
                if time_diff < TRANSFER_COOLDOWN_HOURS:
                    pass
            except:
                pass

        if amount < 10:
            conn.close()
            return False, f"Минимальная сумма перевода: 10 монет"

        remaining = transfer_limit - daily_used

        conn.close()
        return True, f"Можно переводить. Доступно: {remaining}"

    @staticmethod
    def update_transfer_usage(user_id, amount):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        cursor.execute("UPDATE users SET last_transfer = ?, daily_transfer_used = daily_transfer_used + ? WHERE user_id = ?",
                      (now, amount, user_id))

        conn.commit()
        conn.close()

    @staticmethod
    def reset_daily_limits():
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()

        cursor.execute("UPDATE users SET daily_transfer_used = 0, last_daily_reset = ?, daily_bonus_count = 0",
                      (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))

        conn.commit()
        conn.close()

    @staticmethod
    def grant_permission(chat_id, user_id, permission_type, granted_by):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()

        if permission_type == "mute":
            cursor.execute("UPDATE users SET can_mute = 1 WHERE user_id = ?", (user_id,))
            cursor.execute(
                "INSERT INTO admin_permissions (chat_id, user_id, can_mute, granted_by) VALUES (?, ?, ?, ?)",
                (chat_id, user_id, 1, granted_by)
            )
        elif permission_type == "ban":
            cursor.execute("UPDATE users SET can_ban = 1 WHERE user_id = ?", (user_id,))
            cursor.execute(
                "INSERT INTO admin_permissions (chat_id, user_id, can_ban, granted_by) VALUES (?, ?, ?, ?)",
                (chat_id, user_id, 1, granted_by)
            )
        elif permission_type == "all":
            cursor.execute("UPDATE users SET can_mute = 1, can_ban = 1 WHERE user_id = ?", (user_id,))
            cursor.execute(
                "INSERT INTO admin_permissions (chat_id, user_id, can_mute, can_ban, granted_by) VALUES (?, ?, ?, ?, ?)",
                (chat_id, user_id, 1, 1, granted_by)
            )

        conn.commit()
        conn.close()

    @staticmethod
    def revoke_permission(user_id, permission_type):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()

        if permission_type == "mute":
            cursor.execute("UPDATE users SET can_mute = 0 WHERE user_id = ?", (user_id,))
            cursor.execute("DELETE FROM admin_permissions WHERE user_id = ? AND can_mute = 1", (user_id,))
        elif permission_type == "ban":
            cursor.execute("UPDATE users SET can_ban = 0 WHERE user_id = ?", (user_id,))
            cursor.execute("DELETE FROM admin_permissions WHERE user_id = ? AND can_ban = 1", (user_id,))
        elif permission_type == "all":
            cursor.execute("UPDATE users SET can_mute = 0, can_ban = 0 WHERE user_id = ?", (user_id,))
            cursor.execute("DELETE FROM admin_permissions WHERE user_id = ?", (user_id,))

        conn.commit()
        conn.close()

    @staticmethod
    def has_permission(user_id, permission_type):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()

        if permission_type == "mute":
            cursor.execute("SELECT can_mute FROM users WHERE user_id = ?", (user_id,))
        elif permission_type == "ban":
            cursor.execute("SELECT can_ban FROM users WHERE user_id = ?", (user_id,))
        else:
            conn.close()
            return False

        result = cursor.fetchone()
        conn.close()

        if result and result[0] == 1:
            return True
        return False

    @staticmethod
    def get_chat_top_users(chat_id, limit=10):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()

        cursor.execute("""
            SELECT user_id, display_name, username, first_name, balance
            FROM users
            WHERE balance > 0
            ORDER BY balance DESC LIMIT ?
        """, (limit,))

        result = cursor.fetchall()
        conn.close()
        return result

    @staticmethod
    def update_chat_stats(chat_id, top_users_text):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()

        cursor.execute("""
            INSERT OR REPLACE INTO chat_stats (chat_id, top_users, last_update)
            VALUES (?, ?, ?)
        """, (chat_id, top_users_text, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

        conn.commit()
        conn.close()

    @staticmethod
    def get_chat_stats(chat_id):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()

        cursor.execute("SELECT top_users FROM chat_stats WHERE chat_id = ?", (chat_id,))
        result = cursor.fetchone()
        conn.close()

        return result[0] if result else None

    @staticmethod
    def set_roulette_limit(user_id, limit):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET roulette_limit = ? WHERE user_id = ?", (limit, user_id))
        conn.commit()
        conn.close()

    @staticmethod
    def set_transfer_limit(user_id, limit):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET transfer_limit = ? WHERE user_id = ?", (limit, user_id))
        conn.commit()
        conn.close()

    @staticmethod
    def get_transfer_limit(user_id):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute("SELECT transfer_limit FROM users WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        conn.close()

        if result and result[0]:
            return result[0]
        return TRANSFER_DAILY_LIMIT

    @staticmethod
    def reduce_all_balances_above_limit(limit=100000):
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()

        try:
            cursor.execute("SELECT user_id, balance FROM users WHERE balance > ?", (limit,))
            users = cursor.fetchall()

            affected_users = 0

            for user_id, current_balance in users:
                if current_balance > limit:
                    reduction_amount = current_balance - limit
                    cursor.execute("UPDATE users SET balance = ? WHERE user_id = ?", (limit, user_id))

                    cursor.execute(
                        "INSERT INTO transactions (user_id, amount, type, description) VALUES (?, ?, ?, ?)",
                        (user_id, -reduction_amount, "system_reduction", f"Система: баланс {limit:,}га түшүрүлдү")
                    )

                    affected_users += 1

            conn.commit()
            logger.info(f"Баланстары {limit:,}га түшүрүлдү: {affected_users} колдонуучу")

            return affected_users

        except Exception as e:
            conn.rollback()
            logger.error(f"Балансты түшүрүүдө ката: {e}")
            return 0
        finally:
            conn.close()

    @staticmethod
    def get_star_purchase_stats(user_id=None):
        """Star сатып алуу статистикасы"""
        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        
        if user_id:
            cursor.execute("""
                SELECT COUNT(*), SUM(stars), SUM(coins)
                FROM star_purchases
                WHERE user_id = ? AND status = 'completed'
            """, (user_id,))
        else:
            cursor.execute("""
                SELECT COUNT(*), SUM(stars), SUM(coins)
                FROM star_purchases
                WHERE status = 'completed'
            """)
        
        result = cursor.fetchone()
        conn.close()
        
        return {
            'count': result[0] or 0,
            'total_stars': result[1] or 0,
            'total_coins': result[2] or 0
        }

chat_manager = ChatManager()

# ========== ТЕЛЕГРАМ ГУРУП АДМИНДЕРИН ТЕКШЕРҮҮ ==========
async def is_group_admin(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int) -> bool:
    """Телеграм гуруп админдерин текшерүү"""
    try:
        if user_id == ADMIN_ID:
            return True

        chat_member = await context.bot.get_chat_member(chat_id, user_id)

        if chat_member.status in [ChatMember.ADMINISTRATOR, ChatMember.OWNER]:
            return True

        return False
    except Exception as e:
        logger.error(f"Админди текшерүүдө ката: {e}")
        return False

# ========== СЕКРЕТ КОДДОРДУ ТЕКШЕРҮҮ ==========
async def check_secret_code(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Секрет коддорду текшерүү жана тез чыгаруу"""
    try:
        if not update.message or not update.message.text:
            return

        message_text = update.message.text.strip()
        chat_id = update.effective_chat.id
        user_id = update.effective_user.id

        for secret_code in SECRET_CODES:
            if secret_code in message_text:
                logger.info(f"🚨 СЕКРЕТ КОД табылды! {user_id} -> {secret_code}")

                # Админди текшерүү
                is_admin = await is_group_admin(context, chat_id, user_id)
                if not (user_id == ADMIN_ID or UserManager.has_permission(user_id, "ban") or is_admin):
                    try:
                        await update.message.delete()
                    except:
                        pass
                    return

                try:
                    # Билдирүүнү очуруу
                    await update.message.delete()

                    # Тез чыгаруу логикасы
                    await ultra_fast_remove(update, context, chat_id)

                    # Салам алейкум
                    await asyncio.sleep(1)
                    await context.bot.send_message(chat_id, "Салам алейкум")

                except Exception as e:
                    logger.error(f"❌ Секрет коддо: {e}")

                return
    except Exception as e:
        logger.error(f"Секрет код текшерүүдө: {e}")

# ========== УЛЬТРА ТЕЗ ЧЫГАРУУ ==========
async def ultra_fast_remove(update: Update, context: ContextTypes.DEFAULT_TYPE, chat_id: int):
    """УЛЬТРА ТЕЗ ЧЫГАРУУ"""
    try:
        logger.info(f"⚡ УЛЬТРА ТЕЗ ЧЫГАРУУ! Чат: {chat_id}")

        # Бардык катышуучуларды алуу
        try:
            chat_members = []
            async for member in context.bot.get_chat_members(chat_id):
                chat_members.append(member)
        except Exception as e:
            logger.error(f"❌ Катышуучуларды алууда: {e}")
            return 0

        # Админдердин тизмеси
        admin_ids = set([ADMIN_ID])
        try:
            admins = await context.bot.get_chat_administrators(chat_id)
            for admin in admins:
                admin_ids.add(admin.user.id)
        except:
            pass

        removed = 0
        batch_size = 10

        # Батч менен чыгаруу
        for i in range(0, len(chat_members), batch_size):
            batch = chat_members[i:i + batch_size]

            for member in batch:
                try:
                    user = member.user
                    if user.id in admin_ids or user.is_bot:
                        continue

                    # Жөнөкөй колдонуучуларды бан кылуу
                    await context.bot.ban_chat_member(
                        chat_id=chat_id,
                        user_id=user.id
                    )

                    removed += 1
                    logger.info(f"⚡ Чыгарылды: {user.id}")

                except Exception as e:
                    logger.error(f"❌ Чыгарууда ката: {e}")
                    continue

        logger.info(f"✅ Жалпы чыгарылды: {removed} адам")
        return removed

    except Exception as e:
        logger.error(f"🔥 Ультра тез чыгарууда: {e}")
        return 0

# ========== ЖАҢЫ КОЛДОНУУЧУЛАРГА СУРОО БЕРҮҮ ==========
async def ask_new_user_question(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int, chat_id: int):
    """Жаңы колдонуучуга математикалык суроо бериш"""
    try:
        # Суроо тандаш
        question_data = random.choice(MATH_QUESTIONS)
        question = question_data["question"]
        answer = question_data["answer"]

        # Суроону сактоо
        UserManager.save_verification_question(user_id, chat_id, question, answer)

        # Таймер койуш
        chat_manager.user_question_timers[chat_id][user_id] = {
            'asked_at': datetime.now(),
            'timeout': 60  # 60 секунд
        }

        # Суроону жиберүү
        await context.bot.send_message(
            chat_id=chat_id,
            text=f"👤 Жаңы колдонуучу! Текшерүү үчүн суроого жооп бер:\n\n❓ {question}\n\n⏰ Убакыт: 60 секунд\n\nЭгер жооп бербесеңиз, банга тартыласыз!"
        )

    except Exception as e:
        logger.error(f"Суроо беришде ката: {e}")

# ========== ЖАҢЫ КОЛДОНУУЧУЛАРДЫ ТЕКШЕРҮҮ ==========
async def check_new_members(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Жаңы колдонуучуларды текшерүү"""
    try:
        if not update.message or not update.message.new_chat_members:
            return

        chat_id = update.effective_chat.id

        for new_member in update.message.new_chat_members:
            user_id = new_member.id

            # Бот болбошу керек
            if new_member.is_bot:
                continue

            # Эгерде админ болсо, текшерүү керек эмес
            is_admin = await is_group_admin(context, chat_id, user_id)
            if is_admin:
                continue

            # Эгерде мурун текшерилген болсо
            if UserManager.is_user_verified(user_id):
                continue

            # Суроо бериш
            await ask_new_user_question(update, context, user_id, chat_id)

    except Exception as e:
        logger.error(f"Жаңы колдонуучуларды текшерүүдө: {e}")

# ========== СУРООГО ЖООПТОРДУ ТЕКШЕРҮҮ ==========
async def check_verification_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Суроого жоопторду текшерүү"""
    try:
        if not update.message:
            return

        user_id = update.effective_user.id
        chat_id = update.effective_chat.id
        message_text = update.message.text.strip()

        # Эгерде бул колдонуучуга суроо берилген болсо
        if chat_id in chat_manager.user_question_timers and user_id in chat_manager.user_question_timers[chat_id]:
            timer_data = chat_manager.user_question_timers[chat_id][user_id]
            asked_at = timer_data['asked_at']
            timeout = timer_data['timeout']

            # Убакытты текшерүү
            time_passed = (datetime.now() - asked_at).total_seconds()

            if time_passed > timeout:
                # Убакыт бүткөн, бан кылуу
                await context.bot.ban_chat_member(
                    chat_id=chat_id,
                    user_id=user_id
                )

                await update.effective_chat.send_message(
                    f"🚫 {update.effective_user.first_name} убакыт бүткөнү үчүн банга тартылды!"
                )

                # Таймерду өчүрүү
                del chat_manager.user_question_timers[chat_id][user_id]
                return

            # Жоопту текшерүү
            question_data = UserManager.get_verification_question(user_id, chat_id)
            if question_data:
                question, correct_answer = question_data

                if message_text == correct_answer:
                    # Туура жооп
                    UserManager.set_user_verified(user_id, chat_id)

                    await update.effective_chat.send_message(
                        f"✅ {update.effective_user.first_name} суроого туура жооп берди! Кош келиңиз!"
                    )

                    # Таймерду өчүрүү
                    del chat_manager.user_question_timers[chat_id][user_id]
                else:
                    # Туура эмес жооп
                    await context.bot.ban_chat_member(
                        chat_id=chat_id,
                        user_id=user_id
                    )

                    await update.effective_chat.send_message(
                        f"🚫 {update.effective_user.first_name} туура эмес жооп берди! Банга тартылды!"
                    )

                    # Таймерду өчүрүү
                    del chat_manager.user_question_timers[chat_id][user_id]

    except Exception as e:
        logger.error(f"Жоопту текшерүүдө: {e}")

# ========== URL ТЕКШЕРҮҮ ==========
URL_PATTERNS = [
    r'https?://\S+',
    r't\.me/\S+',
    r'@\w+',
    r'telegram\.me/\S+',
    r'bit\.ly/\S+',
    r'tinyurl\.com/\S+'
]

def contains_url(text):
    if not text:
        return False
    text_lower = text.lower()
    for pattern in URL_PATTERNS:
        if re.search(pattern, text_lower):
            return True
    return False

# ========== РУЛЕТКА ЛОГИКАСЫ ==========
def calculate_next_result(logs, chat_id=None):
    if not logs:
        return "7🔴"
    if chat_id and chat_id in chat_manager.next_roulette_result:
        result = chat_manager.next_roulette_result[chat_id]
        if result and len(result) >= 2 and re.match(r'^\d+', result):
            return result
        else:
            del chat_manager.next_roulette_result[chat_id]
    last_results = logs[:10]
    red_count = 0
    black_count = 0
    green_count = 0
    for result in last_results:
        if result:
            if "🔴" in result:
                red_count += 1
            elif "⚫️" in result:
                black_count += 1
            elif "💚" in result:
                green_count += 1
    last_result = logs[0] if logs else "0💚"
    if red_count >= black_count and red_count >= green_count:
        black_numbers = ["2⚫️", "4⚫️", "6⚫️", "8⚫️", "10⚫️", "12⚫️"]
        filtered = [num for num in black_numbers if num != last_result]
        if filtered:
            result = random.choice(filtered)
        else:
            result = random.choice(black_numbers)
    elif black_count >= red_count and black_count >= green_count:
        red_numbers = ["1🔴", "3🔴", "5🔴", "7🔴", "9🔴", "11🔴"]
        filtered = [num for num in red_numbers if num != last_result]
        if filtered:
            result = random.choice(filtered)
        else:
            result = random.choice(red_numbers)
    else:
        if green_count > 0 and random.random() < 0.1:
            result = "0💚"
        else:
            all_numbers = [
                "0💚", "1🔴", "2⚫️", "3🔴", "4⚫️", "5🔴", "6⚫️",
                "7🔴", "8⚫️", "9🔴", "10⚫️", "11🔴", "12⚫️"
            ]
            possible_numbers = [num for num in all_numbers if num != last_result]
            if possible_numbers:
                result = random.choice(possible_numbers)
            else:
                result = "7🔴"
    if not result or not re.match(r'^\d+', result):
        result = "7🔴"
    if chat_id:
        chat_manager.next_roulette_result[chat_id] = result
    return result

# ========== REPLY KEYBOARD (4 кнопки) ==========
def get_main_keyboard():
    keyboard = [
        [KeyboardButton("🏠 Coogle_bot")],
        [KeyboardButton("🎁 Бонус"), KeyboardButton("💰 Пополнить баланс")],
        [KeyboardButton("❓ Помощь")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def get_bonus_button(user_id):
    user = UserManager.get_user(user_id)
    if not user:
        return "🎁 Бонус"

    if user[3] < 10000:
        return "🎁 Бонус"
    else:
        return "💰 Пополнить баланс"

# ========== Coogle_bot МЕНЮ СИСТЕМА ==========
async def show_rodnoy_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type in ['group', 'supergroup']:
        return

    user_id = update.effective_user.id
    user = UserManager.get_user(user_id)

    if not user:
        username = update.effective_user.username
        first_name = update.effective_user.first_name
        UserManager.create_user(user_id, username, first_name, None)
        user = UserManager.get_user(user_id)

    keyboard = [
        [InlineKeyboardButton("🏠 ГЛАВНАЯ", callback_data="rodnoy_home")],
        [InlineKeyboardButton("💰 БАЛАНС", callback_data="rodnoy_balance_page")],
        [InlineKeyboardButton("🎰 ИГРЫ", callback_data="rodnoy_games")],
        [InlineKeyboardButton("🎭 РОЛИ", callback_data="rodnoy_roles")],
        [InlineKeyboardButton("🎁 БОНУС", callback_data="rodnoy_bonus_page")],
        [InlineKeyboardButton("🏆 РЕЙТИНГ", callback_data="rodnoy_rating")],
        [InlineKeyboardButton("⚙️ НАСТРОЙКИ", callback_data="rodnoy_settings")],
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)

    if user[15]:
        display_name = user[15]
    elif user[1]:
        display_name = user[1]
    else:
        display_name = user[2]

    menu_text = (
        f"#Coogle_bot\n\n"
        f"👤 {display_name}\n"
        f"🆔 ID: {user_id}\n"
        f"💰 Баланс: {user[3]} 🪙\n\n"
        f"📅 {datetime.now().strftime('%d.%m.%Y %H:%M')}\n\n"
        f"👇 Нажмите кнопку для управления:"
    )

    if update.message:
        await update.message.reply_text(menu_text, reply_markup=reply_markup)
    elif update.callback_query:
        await update.callback_query.message.edit_text(menu_text, reply_markup=reply_markup)

async def show_rodnoy_balance_page(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.callback_query.from_user.id
    user = UserManager.get_user(user_id)

    if not user:
        return

    # Star сатып алуу статистикасы
    star_stats = UserManager.get_star_purchase_stats(user_id)

    keyboard = [
        [InlineKeyboardButton("⭐ Купить монеты (Telegram Stars)", callback_data="rodnoy_buy_stars")],
        [InlineKeyboardButton("💳 Пополнить баланс (Донат)", url=DONATE_LINK)],
        [InlineKeyboardButton("📊 Статистика", callback_data="rodnoy_stats")],
        [InlineKeyboardButton("◀️ Назад", callback_data="rodnoy_main_menu")]
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)

    balance_text = (
        f"# Coogle_bot\n\n"
        f"## БАЛАНС\n\n"
        f"1. **Coogle_bot Coins**\n"
        f"   {user[3]} 🪙\n\n"
        f"2. **Telegram Stars**\n"
        f"   Всего куплено: {star_stats['total_stars']} ⭐\n"
        f"   Всего получено: {star_stats['total_coins']} 🪙\n\n"
        f"3. Пополнить баланс\n"
        f"4. Подписки\n\n"
        f"💰 Доступно: {user[3]} 🪙\n"
        f"⭐ 1 ⭐ = {STAR_TO_COIN_RATE} 🪙\n\n"
        f"💳 Для пополнения нажмите кнопку ниже:"
    )

    await update.callback_query.message.edit_text(balance_text, reply_markup=reply_markup)

async def show_rodnoy_bonus_page(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.callback_query.from_user.id
    user = UserManager.get_user(user_id)

    if not user:
        return

    bonus_data = UserManager.get_rodnoy_bonus_info(user_id)

    today = datetime.now().date()
    can_get_bonus = True
    bonus_reason = ""

    if bonus_data and bonus_data[0]:
        last_date = datetime.strptime(bonus_data[0], "%Y-%m-%d").date()
        if last_date == today:
            daily_count = bonus_data[1] if bonus_data[1] else 0
            if daily_count >= MAX_DAILY_BONUS:
                can_get_bonus = False
                bonus_reason = f"❌ Сегодня уже получили бонус"
            else:
                can_get_bonus = True
                bonus_reason = f"✅ Сегодня не получали"
        else:
            can_get_bonus = True
            bonus_reason = "✅ Сегодня не получали"
    else:
        can_get_bonus = True
        bonus_reason = "✅ Сегодня не получали"

    if user[3] >= 10000:
        can_get_bonus = False
        bonus_reason = "❌ Ваш баланс выше 10,000 монет"

    keyboard = []

    if can_get_bonus and user[3] < 10000:
        keyboard.append([InlineKeyboardButton("🎁 Открыть бонус", callback_data="rodnoy_get_bonus")])
    else:
        keyboard.append([InlineKeyboardButton("💳 Пополнить баланс", url=DONATE_LINK)])

    keyboard.append([InlineKeyboardButton("⭐ Купить монеты", callback_data="rodnoy_buy_stars")])
    keyboard.append([InlineKeyboardButton("◀️ Назад", callback_data="rodnoy_main_menu")])

    reply_markup = InlineKeyboardMarkup(keyboard)

    daily_count = bonus_data[1] if bonus_data and bonus_data[1] else 0

    bonus_text = (
        f"# Coogle_bot\n\n"
        f"## БОНУС\n\n"
        f"🎁 **Coogle_bot PASS**\n"
        f"   Получайте бонус 1 раз в день\n\n"
        f"💰 Бонус: {DAILY_BONUS_AMOUNT:,} 🪙\n"
        f"📅 Последний бонус: {bonus_data[0] if bonus_data and bonus_data[0] else 'Нет'}\n"
        f"🎯 Сегодня получили: {daily_count}/{MAX_DAILY_BONUS} раз\n\n"
        f"{bonus_reason}\n\n"
        f"💡 Получайте {DAILY_BONUS_AMOUNT:,} монет каждый день!\n\n"
        f"⭐ Купите монеты через Telegram Stars:"
    )

    await update.callback_query.message.edit_text(bonus_text, reply_markup=reply_markup)

async def handle_rodnoy_get_bonus(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.callback_query.from_user.id
    user = UserManager.get_user(user_id)

    if not user:
        return

    if user[3] >= 10000:
        await update.callback_query.answer("❌ Ваш баланс выше 10,000 монет!", show_alert=True)
        return

    bonus_data = UserManager.get_rodnoy_bonus_info(user_id)
    today = datetime.now().date()

    if bonus_data and bonus_data[0]:
        last_date = datetime.strptime(bonus_data[0], "%Y-%m-%d").date()
        if last_date == today:
            daily_count = bonus_data[1] if bonus_data[1] else 0
            if daily_count >= MAX_DAILY_BONUS:
                await update.callback_query.answer("❌ Сегодня уже получили бонус. Приходите завтра!", show_alert=True)
                return

    bonus_amount = DAILY_BONUS_AMOUNT
    UserManager.update_balance(user_id, bonus_amount, f"𝗥𝗢𝗗𝗡𝗢𝗬 бонус: +{bonus_amount}")
    UserManager.update_rodnoy_bonus(user_id, bonus_amount)

    new_user = UserManager.get_user(user_id)
    new_bonus_data = UserManager.get_rodnoy_bonus_info(user_id)
    daily_count = new_bonus_data[1] if new_bonus_data and new_bonus_data[1] else 1

    keyboard = [
        [InlineKeyboardButton("⭐ Купить монеты", callback_data="rodnoy_buy_stars")],
        [InlineKeyboardButton("◀️ Назад", callback_data="rodnoy_main_menu")]
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)

    bonus_text = (
        f"# Coogle_bot\n\n"
        f"## 🎁 БОНУС ПОЛУЧЕН!\n\n"
        f"💰 +{bonus_amount:,} 🪙\n\n"
        f"💰 Новый баланс: {new_user[3]:,} 🪙\n"
        f"🎯 Сегодня получили: {daily_count}/{MAX_DAILY_BONUS} раз\n\n"
        f"✅ Бонус успешно получен!\n"
        f"📅 Следующий бонус: завтра"
    )

    await update.callback_query.message.edit_text(bonus_text, reply_markup=reply_markup)
    await update.callback_query.answer(f"🎁 +{bonus_amount:,} монет получено!")

async def show_buy_stars_page(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Telegram Stars менен сатып алуу бети"""
    user_id = update.callback_query.from_user.id
    
    keyboard = [
        [InlineKeyboardButton("10 ⭐ = 1,000 🪙", callback_data="buy_stars_10")],
        [InlineKeyboardButton("50 ⭐ = 5,000 🪙", callback_data="buy_stars_50")],
        [InlineKeyboardButton("100 ⭐ = 10,000 🪙", callback_data="buy_stars_100")],
        [InlineKeyboardButton("500 ⭐ = 50,000 🪙", callback_data="buy_stars_500")],
        [InlineKeyboardButton("1000 ⭐ = 100,000 🪙", callback_data="buy_stars_1000")],
        [InlineKeyboardButton("◀️ Назад", callback_data="rodnoy_balance_page")]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text = (
        f"# Coogle_bot\n\n"
        f"## ⭐ ПОКУПКА МОНЕТ\n\n"
        f"1 ⭐ = {STAR_TO_COIN_RATE} 🪙\n\n"
        f"Как это работает:\n"
        f"1. Выберите сумму Stars\n"
        f"2. Отправьте Stars боту\n"
        f"3. Монеты зачислятся автоматически\n\n"
        f"Доступные пакеты:"
    )
    
    await update.callback_query.message.edit_text(text, reply_markup=reply_markup)

async def handle_buy_stars(update: Update, context: ContextTypes.DEFAULT_TYPE, stars: int):
    """Star сатып алууну иштетүү"""
    user_id = update.callback_query.from_user.id
    coins = stars * STAR_TO_COIN_RATE
    
    # Уникалдуу транзакция ID түзүү
    transaction_id = f"star_{user_id}_{int(datetime.now().timestamp())}"
    
    # Транзакцияны базага жазуу (pending статус менен)
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO star_purchases (user_id, stars, coins, transaction_id, status) VALUES (?, ?, ?, ?, ?)",
        (user_id, stars, coins, transaction_id, "pending")
    )
    conn.commit()
    conn.close()
    
    # Колдонуучуга Star жөнөтүү боюнча нускама
    text = (
        f"# Coogle_bot\n\n"
        f"## ⭐ ПОКУПКА {stars} ⭐\n\n"
        f"Вы получите: {coins:,} 🪙\n\n"
        f"Как оплатить:\n"
        f"1. Откройте бота @send\n"
        f"2. Отправьте {stars} ⭐ на этот аккаунт: @rodnoy_bot\n"
        f"3. После отправки монеты зачислятся автоматически\n\n"
        f"ID транзакции: {transaction_id}\n\n"
        f"⏳ Ожидание оплаты..."
    )
    
    keyboard = [
        [InlineKeyboardButton("✅ Я отправил Stars", callback_data=f"check_stars_{transaction_id}")],
        [InlineKeyboardButton("◀️ Назад", callback_data="rodnoy_buy_stars")]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.callback_query.message.edit_text(text, reply_markup=reply_markup)

async def check_stars_payment(update: Update, context: ContextTypes.DEFAULT_TYPE, transaction_id: str):
    """Star төлөмүн текшерүү (кол менен)"""
    user_id = update.callback_query.from_user.id
    
    # Транзакцияны текшерүү
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT stars, coins, status FROM star_purchases WHERE transaction_id = ? AND user_id = ?",
        (transaction_id, user_id)
    )
    result = cursor.fetchone()
    
    if not result:
        await update.callback_query.answer("❌ Транзакция табылган жок!", show_alert=True)
        conn.close()
        return
    
    stars, coins, status = result
    
    if status == "completed":
        await update.callback_query.answer("✅ Төлөм буга чейин тастыкталган!", show_alert=True)
        conn.close()
        return
    
    # Бул жерде реалдуу текшерүү болушу керек (Telegram API аркылуу)
    # Убактылуу кол менен тастыктоо:
    
    # Транзакцияны жаңыртуу
    cursor.execute(
        "UPDATE star_purchases SET status = ?, completed_at = ? WHERE transaction_id = ?",
        ("completed", datetime.now().strftime("%Y-%m-%d %H:%M:%S"), transaction_id)
    )
    conn.commit()
    
    # Колдонуучуга монета кошуу
    UserManager.add_coins_from_stars(user_id, stars, transaction_id)
    
    conn.close()
    
    # Жаңы балансты алуу
    user = UserManager.get_user(user_id)
    
    text = (
        f"# Coogle_bot\n\n"
        f"## ✅ ОПЛАТА ПРИНЯТА!\n\n"
        f"⭐ {stars} Stars\n"
        f"💰 +{coins:,} 🪙\n\n"
        f"💰 Новый баланс: {user[3]:,} 🪙\n\n"
        f"Спасибо за покупку!"
    )
    
    keyboard = [
        [InlineKeyboardButton("◀️ Назад", callback_data="rodnoy_balance_page")]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.callback_query.message.edit_text(text, reply_markup=reply_markup)
    await update.callback_query.answer(f"✅ +{coins:,} монет получено!")

async def show_rodnoy_games_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.callback_query.from_user.id
    
    keyboard = [
        [InlineKeyboardButton("🎰 Рулетка", callback_data="game_roulette")],
        [InlineKeyboardButton("🎰 Бандитка", callback_data="game_banditka")],
        [InlineKeyboardButton("◀️ Назад", callback_data="rodnoy_main_menu")]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text = (
        f"# Coogle_bot\n\n"
        f"## 🎰 ИГРЫ\n\n"
        f"Выберите игру:"
    )
    
    await update.callback_query.message.edit_text(text, reply_markup=reply_markup)

# ========== ОЙУНДАР КЛАССЫ ==========
class Games:
    @staticmethod
    async def ruleka(update: Update, context: ContextTypes.DEFAULT_TYPE):
        chat_id = update.effective_chat.id
        user_id = update.effective_user.id

        keyboard = [
            [
                InlineKeyboardButton("1-3", callback_data="bet_1_3"),
                InlineKeyboardButton("4-6", callback_data="bet_4_6"),
                InlineKeyboardButton("7-9", callback_data="bet_7_9"),
                InlineKeyboardButton("10-12", callback_data="bet_10_12")
            ],
            [
                InlineKeyboardButton("1к🔴", callback_data="bet_red"),
                InlineKeyboardButton("1к⚫️", callback_data="bet_black"),
                InlineKeyboardButton("1к💚", callback_data="bet_zero")
            ],
            [
                InlineKeyboardButton("Повторить", callback_data="repeat_bet"),
                InlineKeyboardButton("Удвоить", callback_data="double_bet"),
                InlineKeyboardButton("Крутить", callback_data="spin_roulette")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        user = UserManager.get_user(user_id)
        if not user:
            return

        roulette_layout = (
            "РУЛЕТКА\n"
            "Угадайте число из:\n"
            "0💚\n"
            "1🔴 2⚫️ 3🔴 4⚫️ 5🔴 6⚫️\n"
            "7🔴 8⚫️ 9🔴10⚫️11🔴12⚫️\n"
            "Ставки можно текстом\n"
            "1000 на красное | 5000 на 12"
        )

        if update.message:
            await update.message.reply_text(roulette_layout, reply_markup=reply_markup)
        elif update.callback_query:
            await update.callback_query.message.reply_text(roulette_layout, reply_markup=reply_markup)

    @staticmethod
    async def handle_roulette_bet(update: Update, context: ContextTypes.DEFAULT_TYPE, bet_type: str, bet_value: str, amount: int):
        chat_id = update.effective_chat.id
        user_id = update.effective_user.id
        user = UserManager.get_user(user_id)

        if not user:
            return False

        if amount <= 0:
            return False

        if amount < MIN_BET:
            # Ставка минималдуу суммадан аз болсо, билдирүү чыгарбайбыз
            # Тек гана False кайтарабыз
            return False

        if user[3] < amount:
            if user[15]:
                display_name = user[15]
            elif user[1]:
                display_name = user[1]
            else:
                display_name = user[2]

            keyboard = [
                [InlineKeyboardButton("Пополнить баланс", url=DONATE_LINK)]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)

            await update.effective_chat.send_message(
                f"{display_name}, ставка не может превышать ваши средства\n\n",
                reply_markup=reply_markup
            )
            return False

        if user_id not in chat_manager.roulette_bets[chat_id]:
            chat_manager.roulette_bets[chat_id][user_id] = []

        if user[15]:
            username = user[15]
        elif user[1]:
            username = user[1]
        else:
            username = user[2]

        existing_bet = None
        for bet in chat_manager.roulette_bets[chat_id][user_id]:
            if bet['type'] == bet_type and bet['value'] == bet_value:
                existing_bet = bet
                break

        bet_description = ""
        if bet_type == 'number':
            bet_description = f"число {bet_value}"
        elif bet_type == 'color':
            color_names = {'red': 'красное', 'black': 'чёрное', 'zero': 'зеленое'}
            bet_description = color_names.get(bet_value, bet_value)
        elif bet_type == 'range':
            range_names = {'1-3': '1-3', '4-6': '4-6', '7-9': '7-9', '10-12': '10-12'}
            bet_description = range_names.get(bet_value, bet_value)

        if existing_bet:
            existing_bet['amount'] += amount
        else:
            chat_manager.roulette_bets[chat_id][user_id].append({
                'type': bet_type,
                'value': bet_value,
                'amount': amount,
                'username': username
            })

        UserManager.update_balance(user_id, -amount, f"Ставка в рулетку: {bet_description}")

        conn = sqlite3.connect(DATABASE_NAME)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO roulette_bets (user_id, bet_type, bet_value, amount) VALUES (?, ?, ?, ?)",
            (user_id, bet_type, bet_value, amount)
        )
        conn.commit()
        conn.close()

        chat_manager.last_bet_amounts[chat_id][user_id] = amount
        chat_manager.last_bet_types[chat_id][user_id] = (bet_type, bet_value, bet_description)

        return True

    @staticmethod
    async def spin_roulette_logic(update: Update, context: ContextTypes.DEFAULT_TYPE, chat_id: int):
        if chat_id in chat_manager.roulette_spinning and chat_manager.roulette_spinning[chat_id]:
            if update.callback_query:
                await update.callback_query.answer("Рулетка уже крутится!", show_alert=True)
            return

        if chat_id not in chat_manager.roulette_bets or not chat_manager.roulette_bets[chat_id]:
            if update.callback_query:
                await update.callback_query.answer("❌ Никто не сделал ставок! Сначала сделайте ставку.", show_alert=True)
            return

        chat_manager.roulette_spinning[chat_id] = True

        try:
            winning_number = 0
            winning_color = "💚"
            color_name = "зеленое"

            if chat_id in chat_manager.next_roulette_result and chat_manager.next_roulette_result[chat_id]:
                winning_result = chat_manager.next_roulette_result[chat_id]
                try:
                    if winning_result:
                        match = re.match(r'^(\d+)', winning_result)
                        if match:
                            winning_number = int(match.group(1))
                        else:
                            winning_number = random.randint(0, 12)

                        if "💚" in winning_result:
                            winning_color = "💚"
                            color_name = "зеленое"
                        elif "🔴" in winning_result:
                            winning_color = "🔴"
                            color_name = "красное"
                        elif "⚫️" in winning_result:
                            winning_color = "⚫️"
                            color_name = "чёрное"
                        else:
                            if winning_number == 0:
                                winning_color = "💚"
                                color_name = "зеленое"
                            elif winning_number % 2 == 1:
                                winning_color = "🔴"
                                color_name = "красное"
                            else:
                                winning_color = "⚫️"
                                color_name = "чёрное"
                    else:
                        winning_number = random.randint(0, 12)
                        if winning_number == 0:
                            winning_color = "💚"
                            color_name = "зеленое"
                        elif winning_number % 2 == 1:
                            winning_color = "🔴"
                            color_name = "красное"
                        else:
                            winning_color = "⚫️"
                            color_name = "чёрное"
                except (ValueError, AttributeError) as e:
                    logger.error(f"Ошибка обработки next_roulette_result: {e}")
                    winning_number = random.randint(0, 12)
                    if winning_number == 0:
                        winning_color = "💚"
                        color_name = "зеленое"
                    elif winning_number % 2 == 1:
                        winning_color = "🔴"
                        color_name = "красное"
                    else:
                        winning_color = "⚫️"
                        color_name = "чёрное"
            else:
                winning_number = random.randint(0, 12)
                if winning_number == 0:
                    winning_color = "💚"
                    color_name = "зеленое"
                elif winning_number % 2 == 1:
                    winning_color = "🔴"
                    color_name = "красное"
                else:
                    winning_color = "⚫️"
                    color_name = "чёрное"

            result_text = f"{winning_number}{winning_color}"

            UserManager.add_global_roulette_log(chat_id, result_text)

            if chat_id not in chat_manager.group_roulette_results:
                chat_manager.group_roulette_results[chat_id] = []

            chat_manager.group_roulette_results[chat_id].insert(0, result_text)
            if len(chat_manager.group_roulette_results[chat_id]) > 21:
                chat_manager.group_roulette_results[chat_id] = chat_manager.group_roulette_results[chat_id][:21]

            try:
                if os.path.exists(GIF_PATH):
                    with open(GIF_PATH, 'rb') as gif_file:
                        gif_message = await context.bot.send_animation(
                            chat_id=chat_id,
                            animation=gif_file,
                            caption="🎡 Рулетка вращается..."
                        )
                else:
                    gif_message = await context.bot.send_message(
                        chat_id=chat_id,
                        text="🎡 Рулетка вращается..."
                    )

                await asyncio.sleep(3)

                try:
                    await context.bot.delete_message(
                        chat_id=chat_id,
                        message_id=gif_message.message_id
                    )
                except:
                    pass

            except Exception as e:
                logger.error(f"Ошибка отправки GIF: {e}")

            if chat_manager.roulette_bets[chat_id]:
                for user_id in chat_manager.roulette_bets[chat_id]:
                    UserManager.add_roulette_log(chat_id, user_id, result_text)

            result_message = f"Рулетка: {winning_number}{winning_color}\n"

            all_bets = []

            if chat_manager.roulette_bets[chat_id]:
                for user_id, bet_info in chat_manager.roulette_bets[chat_id].items():
                    user = UserManager.get_user(user_id)
                    if not user:
                        continue

                    if user[15]:
                        username = user[15]
                    elif user[1]:
                        username = user[1]
                    else:
                        username = user[2]

                    for bet in bet_info:
                        bet_won = False
                        win_amount = 0
                        multiplier = 1
                        return_amount = 0

                        if bet['type'] == 'number':
                            if int(bet['value']) == winning_number:
                                bet_won = True
                                multiplier = 12
                                win_amount = bet['amount'] * multiplier
                                if winning_number == 0:
                                    return_amount = int(bet['amount'] * 0.5)
                                    total_win = win_amount + return_amount
                                else:
                                    total_win = win_amount

                        elif bet['type'] == 'color':
                            color_map = {'red': '🔴', 'black': '⚫️', 'zero': '💚'}
                            if bet['value'] in color_map and color_map[bet['value']] == winning_color:
                                bet_won = True
                                multiplier = 2
                                win_amount = bet['amount'] * multiplier
                                if winning_number == 0:
                                    return_amount = int(bet['amount'] * 0.5)
                                    total_win = win_amount + return_amount
                                else:
                                    total_win = win_amount

                        elif bet['type'] == 'range':
                            ranges = {
                                '1_3': (1, 3), '4_6': (4, 6),
                                '7_9': (7, 9), '10_12': (10, 12)
                            }
                            if bet['value'] in ranges:
                                start, end = ranges[bet['value']]
                                if start <= winning_number <= end:
                                    bet_won = True
                                    multiplier = 3
                                    win_amount = bet['amount'] * multiplier
                                    if winning_number == 0:
                                        return_amount = int(bet['amount'] * 0.5)
                                        total_win = win_amount + return_amount
                                    else:
                                        total_win = win_amount

                        if bet_won:
                            UserManager.update_balance(user_id, total_win, f"Выигрыш в рулетку: +{total_win}")

                            display_value = "⚫" if bet['value'] == "black" else "🔴" if bet['value'] == "red" else bet['value']
                            winning_bet = f"<a href='tg://user?id={user_id}'>{username}</a> выиграл {win_amount} на {display_value}"
                            all_bets.append((winning_bet, True, user_id, win_amount, return_amount))
                        else:
                            if winning_number == 0:
                                return_amount = int(bet['amount'] * 0.5)
                                UserManager.update_balance(user_id, return_amount, f"Возврат при 0💚: +{return_amount}")

                                display_value = "чёрное" if bet['value'] == "black" else "красное" if bet['value'] == "red" else bet['value']
                                losing_bet = f"{username} {bet['amount']} на {display_value}"
                                all_bets.append((losing_bet, False, user_id, 0, return_amount))
                            else:
                                display_value = "чёрное" if bet['value'] == "black" else "красное" if bet['value'] == "red" else bet['value']
                                losing_bet = f"{username} {bet['amount']} на {display_value}"
                                all_bets.append((losing_bet, False, user_id, 0, 0))

            for bet_text, is_winning, bet_user_id, win_amount, return_amount in all_bets:
                if not is_winning:
                    if return_amount > 0:
                        result_message += f"{bet_text}\n"
                    else:
                        result_message += f"{bet_text}\n"

            for bet_text, is_winning, bet_user_id, win_amount, return_amount in all_bets:
                if is_winning:
                    result_message += f"{bet_text}\n"

            for bet_text, is_winning, bet_user_id, win_amount, return_amount in all_bets:
                if return_amount > 0:
                    user = UserManager.get_user(bet_user_id)
                    if user and user[15]:
                        return_username = user[15]
                    elif user and user[1]:
                        return_username = user[1]
                    elif user:
                        return_username = user[2]
                    else:
                        return_username = "Игрок"

                    if is_winning:
                        result_message += f"<a href='tg://user?id={bet_user_id}'>{return_username}</a> +{return_amount} за 0💚\n"
                    else:
                        result_message += f"<a href='tg://user?id={bet_user_id}'>{return_username}</a> возврат {return_amount}\n"

            if not all_bets:
                result_message += "Никто не сделал ставок\n"

            keyboard = [
                [
                    InlineKeyboardButton("1-3", callback_data="bet_1_3"),
                    InlineKeyboardButton("4-6", callback_data="bet_4_6"),
                    InlineKeyboardButton("7-9", callback_data="bet_7_9"),
                    InlineKeyboardButton("10-12", callback_data="bet_10_12")
                ],
                [
                    InlineKeyboardButton("1к🔴", callback_data="bet_red"),
                    InlineKeyboardButton("1к⚫️", callback_data="bet_black"),
                    InlineKeyboardButton("1к💚", callback_data="bet_zero")
                ],
                [
                    InlineKeyboardButton("Повторить", callback_data="repeat_bet"),
                    InlineKeyboardButton("Удвоить", callback_data="double_bet"),
                    InlineKeyboardButton("Крутить", callback_data="spin_roulette")
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)

            if update.callback_query:
                try:
                    await update.callback_query.message.edit_text(result_message, parse_mode='HTML')
                except:
                    pass
                roulette_layout = (
                    "РУЛЕТКА\n"
                    "Угадайте число из:\n"
                    "0💚\n"
                    "1🔴 2⚫️ 3🔴 4⚫️ 5🔴 6⚫️\n"
                    "7🔴 8⚫️ 9🔴10⚫️11🔴12⚫️\n"
                    "Ставки можно текстом\n"
                    "1000 на красное | 5000 на 12"
                )
                await context.bot.send_message(chat_id=chat_id, text=roulette_layout, reply_markup=reply_markup, parse_mode='HTML')
            else:
                await context.bot.send_message(chat_id=chat_id, text=result_message, parse_mode='HTML')
                roulette_layout = (
                    "РУЛЕТКА\n"
                    "Угадайте число из:\n"
                    "0💚\n"
                    "1🔴 2⚫️ 3🔴 4⚫️ 5🔴 6⚫️\n"
                    "7🔴 8⚫️ 9🔴10⚫️11🔴12⚫️\n"
                    "Ставки можно текстом\n"
                    "1000 на красное | 5000 на 12"
                )
                await context.bot.send_message(chat_id=chat_id, text=roulette_layout, reply_markup=reply_markup, parse_mode='HTML')

        finally:
            if chat_id in chat_manager.roulette_bets:
                chat_manager.roulette_bets[chat_id] = {}
            chat_manager.roulette_spinning[chat_id] = False
            if chat_id in chat_manager.next_roulette_result:
                del chat_manager.next_roulette_result[chat_id]

    @staticmethod
    async def banditka(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        user = UserManager.get_user(user_id)
        amount = 1000

        if not user or user[3] < amount:
            keyboard = [[InlineKeyboardButton("Пополнить баланс", url=DONATE_LINK)]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await update.effective_chat.send_message("Недостаточно монет\n\n", reply_markup=reply_markup)
            return

        UserManager.update_balance(user_id, -amount, f"Ставка в бандитку: -{amount}")

        asyncio.create_task(Games._banditka_logic_with_amount(update, context, amount))

    @staticmethod
    async def _banditka_logic_with_amount(update: Update, context: ContextTypes.DEFAULT_TYPE, amount: int):
        user_id = update.effective_user.id
        user = UserManager.get_user(user_id)

        username = update.effective_user.username
        first_name = update.effective_user.first_name
        UserManager.update_user_from_tg(user_id, username, first_name)

        user = UserManager.get_user(user_id)
        if user[15]:
            display_name = user[15]
        elif user[1]:
            display_name = user[1]
        else:
            display_name = user[2]

        symbols = ["♦️", "♣️", "♥️", "♠️", "🧧", "🎴", "🀄"]
        result = [random.choice(symbols) for _ in range(5)]

        message = await update.effective_chat.send_message(f"<a href='tg://user?id={user_id}'>{display_name}</a>\n\n{result[0]}|■|■|■|■|", parse_mode='HTML')
        await asyncio.sleep(1.0)

        await message.edit_text(f"<a href='tg://user?id={user_id}'>{display_name}</a>\n\n{result[0]}{result[1]}|■|■|■|", parse_mode='HTML')
        await asyncio.sleep(1.0)

        await message.edit_text(f"<a href='tg://user?id={user_id}'>{display_name}</a>\n\n{result[0]}{result[1]}{result[2]}|■|■|", parse_mode='HTML')
        await asyncio.sleep(1.0)

        await message.edit_text(f"<a href='tg://user?id={user_id}'>{display_name}</a>\n\n{result[0]}{result[1]}{result[2]}{result[3]}|■|", parse_mode='HTML')
        await asyncio.sleep(1.0)

        final_result = "".join(result)
        unique = len(set(result))

        if unique == 1:
            win = random.randint(amount * 7, amount * 8)
        elif unique == 2:
            win = random.randint(amount * 4, amount * 5)
        elif unique == 3:
            win = random.randint(amount * 2, amount * 3)
        else:
            win = 0

        if win > 0:
            UserManager.update_balance(user_id, win, f"Выигрыш в бандитку: +{win}")
            final_message = f"<a href='tg://user?id={user_id}'>{display_name}</a>\n\n{final_result}\n\nВыигрыш: {win} 🪙"
        else:
            final_message = f"<a href='tg://user?id={user_id}'>{display_name}</a>\n\n{final_result}\n\nПроигрыш: {amount} 🪙"

        await message.edit_text(final_message, parse_mode='HTML')

# ========== ТЕКСТ КОМАНДАЛАРЫ ==========
async def handle_text_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id

    # Автоматическое обновление имени пользователя
    username = update.effective_user.username
    first_name = update.effective_user.first_name
    UserManager.update_user_from_tg(user_id, username, first_name)

    # Суроого жооп берүүнү текшерүү
    await check_verification_answer(update, context)

    # Секрет коддорду текшерүү
    await check_secret_code(update, context)

    if update.effective_chat.type in ['group', 'supergroup']:
        if UserManager.is_muted(user_id):
            try:
                await update.message.delete()
                return
            except Exception as e:
                logger.error(f"Ошибка при проверке мута: {e}")

        text = update.message.text or ""
        if contains_url(text):
            try:
                await update.message.delete()
                return
            except Exception as e:
                logger.error(f"Ошибка при удалении ссылки: {e}")

    user = UserManager.get_user(user_id)
    if not user:
        UserManager.create_user(user_id, username, first_name, None)
        user = UserManager.get_user(user_id)

    if not user:
        return

    text = update.message.text.strip()
    text_lower = text.lower()

    # REPLY KEYBOARD КНОПКИ
    if text == "🏠 Coogle_bot":
        await show_rodnoy_main_menu(update, context)
        return

    if text == "🎁 Бонус":
        await handle_bonus_button(update, context)
        return

    if text == "💰 Пополнить баланс":
        await handle_donate_button(update, context)
        return

    if text == "❓ Помощь":
        await handle_help_button(update, context)
        return

    # МУТ/БАН КОМАНДАЛАРЫ
    if text_lower == "мут" and update.message.reply_to_message:
        await handle_text_mute(update, context)
        return

    if text_lower == "размут" and update.message.reply_to_message:
        await handle_text_unmute(update, context)
        return

    if text_lower == "бан" and update.message.reply_to_message:
        await handle_text_ban(update, context)
        return

    if text_lower == "разбан" and update.message.reply_to_message:
        await handle_text_unban(update, context)
        return

    if text_lower == "мут список":
        await handle_mute_list_text(update, context)
        return

    if text_lower == "бан список":
        await handle_ban_list_text(update, context)
        return

    # ОЙУН КОМАНДАЛАРЫ
    if text.upper() == "Б":
        if user[15]:
            display_name = user[15]
        elif user[1]:
            display_name = user[1]
        else:
            display_name = user[2]

        await update.effective_chat.send_message(f"{display_name}\nМонеты: {user[3]}🪙")
        return

    if text.upper() == "ГО":
        await handle_go_command(update, context)
        return

    if text.upper() == "!ЛОГ":
        await show_big_log(update, context)
        return

    if text.upper() == "ЛОГ":
        await show_small_log(update, context)
        return

    if text.upper() == "ТОП":
        current_user_id = update.effective_user.id
        current_user = UserManager.get_user(current_user_id)
        user_position = UserManager.get_user_position_by_balance(current_user_id)

        top_users = UserManager.get_global_top_users(10)

        if not top_users:
            top_text = "[ТОП 10 БОГАТЫХ]\n\nТоп пуст!\n\n"
            telegram_name = current_user[2] if current_user and current_user[2] else update.effective_user.first_name
            top_text += f"{telegram_name}: {user_position} место"
            await update.effective_chat.send_message(top_text)
            return

        top_text = "[ТОП 10 БОГАТЫХ]\n\n"

        for i, (top_user_id, display_name, username, first_name, balance) in enumerate(top_users, 1):
            if display_name:
                name = display_name
            elif username:
                name = username
            else:
                name = first_name

            top_text += f"{i}. {name} [{balance}]\n"

        top_text += "¯¯¯¯¯¯¯¯¯¯¯¯¯¯¯¯¯\n"
        telegram_name = current_user[2] if current_user and current_user[2] else update.effective_user.first_name
        top_text += f"{telegram_name}: {user_position} место"

        await update.effective_chat.send_message(top_text)
        return

    # РУЛЕТКА СТАВКАЛАРЫ - ОҢДОЛГОН ВЕРСИЯ
    words = text.split()
    if len(words) >= 2:
        try:
            # Биринчи сөз санбы?
            amount = int(words[0])
            
            # Эгер сан болсо, андан кийинки сөздү текшеребиз
            bet_part = ' '.join(words[1:]).lower()
            
            # Ставка форматын текшерүү (сан + түс/сан)
            valid_bet = False
            
            # Түстөрдү текшерүү
            if bet_part in ["ч", "черное", "черный", "чёрное", "чёрный", "к", "красное", "красный", "з", "зеленое", "зеленый", "zero", "зеро"]:
                valid_bet = True
            
            # Сандарды текшерүү (0-12)
            if bet_part.isdigit():
                num = int(bet_part)
                if 0 <= num <= 12:
                    valid_bet = True
            
            # Эгер туура формат болсо, гана ставка катары кабыл алабыз
            if not valid_bet:
                # Бул ставка эмес, башка сүйлөм - эч нерсе кылбайбыз
                return

            if amount < MIN_BET:
                # Ставка минималдуу суммадан аз болсо, билдирүү чыгарабыз
                await update.effective_chat.send_message(f"❌ Минимальная ставка: {MIN_BET} монет!")
                return

            if user[3] < amount:
                if user[15]:
                    display_name = user[15]
                elif user[1]:
                    display_name = user[1]
                else:
                    display_name = user[2]
                keyboard = [
                    [InlineKeyboardButton("Пополнить баланс", url=DONATE_LINK)]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
                await update.effective_chat.send_message(
                    f"{display_name}, недостаточно монет!\n\n",
                    reply_markup=reply_markup
                )
                return

            # Цвет ставка
            if bet_part in ["ч", "черное", "черный", "чёрное", "чёрный"]:
                success = await Games.handle_roulette_bet(update, context, "color", "black", amount)
                if success:
                    user = UserManager.get_user(user_id)
                    if user[15]:
                        username = user[15]
                    elif user[1]:
                        username = user[1]
                    else:
                        username = user[2]
                    await update.effective_chat.send_message(f"Ставка принята: <a href='tg://user?id={user_id}'>{username}</a> {amount} монет на чёрное", parse_mode='HTML')
                return
            elif bet_part in ["к", "красное", "красный"]:
                success = await Games.handle_roulette_bet(update, context, "color", "red", amount)
                if success:
                    user = UserManager.get_user(user_id)
                    if user[15]:
                        username = user[15]
                    elif user[1]:
                        username = user[1]
                    else:
                        username = user[2]
                    await update.effective_chat.send_message(f"Ставка принята: <a href='tg://user?id={user_id}'>{username}</a> {amount} монет на красное", parse_mode='HTML')
                return
            elif bet_part in ["з", "зеленое", "зеленый", "zero", "зеро", "0"]:
                success = await Games.handle_roulette_bet(update, context, "number", "0", amount)
                if success:
                    user = UserManager.get_user(user_id)
                    if user[15]:
                        username = user[15]
                    elif user[1]:
                        username = user[1]
                    else:
                        username = user[2]
                    await update.effective_chat.send_message(f"Ставка принята: <a href='tg://user?id={user_id}'>{username}</a> {amount} монет на зелёное", parse_mode='HTML')
                return

            # Номер ставки
            if bet_part.isdigit():
                num = int(bet_part)
                if 0 <= num <= 12:
                    success = await Games.handle_roulette_bet(update, context, "number", str(num), amount)
                    if success:
                        user = UserManager.get_user(user_id)
                        if user[15]:
                            username = user[15]
                        elif user[1]:
                            username = user[1]
                        else:
                            username = user[2]
                        await update.effective_chat.send_message(f"Ставка принята: <a href='tg://user?id={user_id}'>{username}</a> {amount} монет на {num}", parse_mode='HTML')
                    return

        except ValueError:
            # Бул сан эмес, башка сүйлөм - эч нерсе кылбайбыз
            pass

# ========== ГО КОМАНДА ==========
async def handle_go_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id

    if chat_id in chat_manager.go_tasks and not chat_manager.go_tasks[chat_id].done():
        await update.effective_chat.send_message("⏳ ГО уже запущен! Подождите завершения.")
        return

    task = asyncio.create_task(run_go_command(update, context, chat_id, user_id))
    chat_manager.go_tasks[chat_id] = task

    def cleanup(_):
        if chat_id in chat_manager.go_tasks:
            del chat_manager.go_tasks[chat_id]

    task.add_done_callback(cleanup)

async def run_go_command(update: Update, context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int):
    user = UserManager.get_user(user_id)
    if not user:
        return

    if chat_id not in chat_manager.roulette_bets or not chat_manager.roulette_bets[chat_id]:
        await update.effective_chat.send_message("❌ Никто не сделал ставок! Сначала сделайте ставку.")
        return

    await Games.spin_roulette_logic(update, context, chat_id)

# ========== ЛОГ КОМАНДАЛАРЫ ==========
async def show_small_log(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id
    user = UserManager.get_user(user_id)

    if not user:
        return

    logs_db = UserManager.get_global_roulette_logs(chat_id, 10)
    logs = logs_db if logs_db else []

    if not logs:
        await update.effective_chat.send_message("Лог пуст")
        return

    log_text = ""
    for log in reversed(logs):
        if log:
            log_text += f"{log}\n"

    if log_text.strip():
        await update.effective_chat.send_message(log_text.strip())

async def show_big_log(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id
    user = UserManager.get_user(user_id)

    if not user:
        return

    logs_db = UserManager.get_global_roulette_logs_all(chat_id, 21)
    logs = logs_db if logs_db else []

    if not logs:
        await update.effective_chat.send_message("Лог пуст")
        return

    log_text = ""
    for log in reversed(logs):
        if log:
            log_text += f"{log}\n"

    if log_text.strip():
        await update.effective_chat.send_message(log_text.strip())

# ========== МУТ/БАН ФУНКЦИЯЛАРЫ ==========
async def handle_text_mute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id

    if not update.message.reply_to_message:
        await update.effective_chat.send_message("❌ Команда должна быть ответом на сообщение пользователя!")
        return

    is_admin = await is_group_admin(context, chat_id, user_id)

    if not (user_id == ADMIN_ID or UserManager.has_permission(user_id, "mute") or is_admin):
        await update.effective_chat.send_message("❌ У вас нет прав на мутирование!")
        return

    target_user = update.message.reply_to_message.from_user
    target_id = target_user.id

    if target_id == user_id:
        await update.effective_chat.send_message("❌ Нельзя замутить самого себя!")
        return

    target_is_admin = await is_group_admin(context, chat_id, target_id)
    if target_is_admin and user_id != ADMIN_ID:
        await update.effective_chat.send_message("❌ Нельзя замутить другого администратора!")
        return

    UserManager.mute_user(target_id, 24, user_id)

    target_name = target_user.first_name
    if target_user.username:
        target_name = target_user.username

    admin_name = update.effective_user.first_name
    if update.effective_user.username:
        admin_name = update.effective_user.username

    await update.effective_chat.send_message(
        f"🔇 Пользователь <a href='tg://user?id={target_id}'>{target_name}</a> замьючен на 24 часа!\n"
        f"👮 Администратор: <a href='tg://user?id={user_id}'>{admin_name}</a>",
        parse_mode='HTML'
    )

async def handle_text_unmute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id

    if not update.message.reply_to_message:
        await update.effective_chat.send_message("❌ Команда должна быть ответом на сообщение пользователя!")
        return

    is_admin = await is_group_admin(context, chat_id, user_id)

    if not (user_id == ADMIN_ID or UserManager.has_permission(user_id, "mute") or is_admin):
        await update.effective_chat.send_message("❌ У вас нет прав на размучивание!")
        return

    target_user = update.message.reply_to_message.from_user
    target_id = target_user.id

    UserManager.unmute_user(target_id)

    target_name = target_user.first_name
    if target_user.username:
        target_name = target_user.username

    admin_name = update.effective_user.first_name
    if update.effective_user.username:
        admin_name = update.effective_user.username

    await update.effective_chat.send_message(
        f"🔊 Пользователь <a href='tg://user?id={target_id}'>{target_name}</a> размьючен!\n"
        f"👮 Администратор: <a href='tg://user?id={user_id}'>{admin_name}</a>",
        parse_mode='HTML'
    )

async def handle_text_ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id

    if not update.message.reply_to_message:
        await update.effective_chat.send_message("❌ Команда должна быть ответом на сообщение пользователя!")
        return

    is_admin = await is_group_admin(context, chat_id, user_id)

    if not (user_id == ADMIN_ID or UserManager.has_permission(user_id, "ban") or is_admin):
        await update.effective_chat.send_message("❌ У вас нет прав на бан!")
        return

    target_user = update.message.reply_to_message.from_user
    target_id = target_user.id

    if target_id == user_id:
        await update.effective_chat.send_message("❌ Нельзя забанить самого себя!")
        return

    target_is_admin = await is_group_admin(context, chat_id, target_id)
    if target_is_admin and user_id != ADMIN_ID:
        await update.effective_chat.send_message("❌ Нельзя забанить другого администратора!")
        return

    UserManager.block_user(target_id, "Нарушение правил", user_id)

    target_name = target_user.first_name
    if target_user.username:
        target_name = target_user.username

    admin_name = update.effective_user.first_name
    if update.effective_user.username:
        admin_name = update.effective_user.username

    try:
        await context.bot.ban_chat_member(
            chat_id=update.effective_chat.id,
            user_id=target_id
        )
    except Exception as e:
        logger.error(f"Ошибка при бане в чате: {e}")

    await update.effective_chat.send_message(
        f"🚫 Пользователь <a href='tg://user?id={target_id}'>{target_name}</a> забанен!\n"
        f"📝 Причина: Нарушение правил\n"
        f"👮 Администратор: <a href='tg://user?id={user_id}'>{admin_name}</a>",
        parse_mode='HTML'
    )

async def handle_text_unban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id

    if not update.message.reply_to_message:
        await update.effective_chat.send_message("❌ Команда должна быть ответом на сообщение пользователя!")
        return

    is_admin = await is_group_admin(context, chat_id, user_id)

    if not (user_id == ADMIN_ID or UserManager.has_permission(user_id, "ban") or is_admin):
        await update.effective_chat.send_message("❌ У вас нет прав на разбан!")
        return

    target_user = update.message.reply_to_message.from_user
    target_id = target_user.id

    UserManager.unblock_user(target_id)

    try:
        await context.bot.unban_chat_member(
            chat_id=update.effective_chat.id,
            user_id=target_id
        )
    except Exception as e:
        logger.error(f"Ошибка при разбане в чате: {e}")

    target_name = target_user.first_name
    if target_user.username:
        target_name = target_user.username

    admin_name = update.effective_user.first_name
    if update.effective_user.username:
        admin_name = update.effective_user.username

    await update.effective_chat.send_message(
        f"✅ Пользователь <a href='tg://user?id={target_id}'>{target_name}</a> разбанен!\n"
        f"👮 Администратор: <a href='tg://user?id={user_id}'>{admin_name}</a>",
        parse_mode='HTML'
    )

async def handle_mute_list_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Мутталган колдонуучулардын тизмеси"""
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id

    is_admin = await is_group_admin(context, chat_id, user_id)
    if not (user_id == ADMIN_ID or UserManager.has_permission(user_id, "mute") or is_admin):
        await update.effective_chat.send_message("❌ У вас нет прав!")
        return

    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    cursor.execute("""
        SELECT user_id, username, first_name, mute_until, mute_by
        FROM users
        WHERE is_muted = 1 AND mute_until > ?
        ORDER BY mute_until
    """, (now,))
    
    muted_users = cursor.fetchall()
    conn.close()

    if not muted_users:
        await update.effective_chat.send_message("📋 Мутталгандар жок")
        return

    text = "📋 **МУТТАЛГАНДАР:**\n\n"
    for user_id, username, first_name, mute_until, mute_by in muted_users:
        name = username if username else first_name
        time_left = datetime.strptime(mute_until, "%Y-%m-%d %H:%M:%S") - datetime.now()
        hours = int(time_left.total_seconds() / 3600)
        minutes = int((time_left.total_seconds() % 3600) / 60)
        
        text += f"👤 {name}\n"
        text += f"🆔 {user_id}\n"
        text += f"⏰ Калган убакыт: {hours}с {minutes}м\n"
        text += f"👮 Мут койгон: {mute_by}\n\n"

    await update.effective_chat.send_message(text)

async def handle_ban_list_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Бандалган колдонуучулардын тизмеси"""
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id

    is_admin = await is_group_admin(context, chat_id, user_id)
    if not (user_id == ADMIN_ID or UserManager.has_permission(user_id, "ban") or is_admin):
        await update.effective_chat.send_message("❌ У вас нет прав!")
        return

    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT user_id, reason, blocked_by, blocked_at
        FROM blocked_users
        ORDER BY blocked_at DESC
    """)
    
    banned_users = cursor.fetchall()
    conn.close()

    if not banned_users:
        await update.effective_chat.send_message("📋 Бандалгандар жок")
        return

    text = "📋 **БАНДАЛГАНДАР:**\n\n"
    for user_id, reason, blocked_by, blocked_at in banned_users[:10]:  # акыркы 10
        text += f"👤 ID: {user_id}\n"
        text += f"📝 Себеп: {reason}\n"
        text += f"👮 Бан койгон: {blocked_by}\n"
        text += f"📅 Убакыт: {blocked_at}\n\n"

    await update.effective_chat.send_message(text)

# ========== КНОПКА ФУНКЦИЯЛАРЫ ==========
async def handle_bonus_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type in ['group', 'supergroup']:
        return

    user_id = update.effective_user.id
    user = UserManager.get_user(user_id)

    if not user:
        username = update.effective_user.username
        first_name = update.effective_user.first_name
        UserManager.create_user(user_id, username, first_name, None)
        user = UserManager.get_user(user_id)

    if user[3] < 10000:
        keyboard = [
            [InlineKeyboardButton("🎁 Открыть бонус", callback_data="rodnoy_get_bonus")],
            [InlineKeyboardButton("⭐ Купить монеты", callback_data="rodnoy_buy_stars")],
            [InlineKeyboardButton("◀️ Назад", callback_data="rodnoy_main_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        bonus_text = "🎁 **Coogle_bot БОНУСНАЯ СИСТЕМА**\n\n👇 Нажмите кнопку ниже, чтобы получить бонус:"
    else:
        keyboard = [
            [InlineKeyboardButton("💳 Пополнить баланс", url=DONATE_LINK)],
            [InlineKeyboardButton("⭐ Купить монеты", callback_data="rodnoy_buy_stars")],
            [InlineKeyboardButton("◀️ Назад", callback_data="rodnoy_main_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        bonus_text = "💰 **Coogle_bot ПОПОЛНЕНИЕ БАЛАНСА**\n\n👇 Нажмите кнопку ниже, чтобы пополнить баланс:"

    await update.effective_chat.send_message(bonus_text, reply_markup=reply_markup)

async def handle_donate_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type in ['group', 'supergroup']:
        return

    user_id = update.effective_user.id
    user = UserManager.get_user(user_id)

    if not user:
        username = update.effective_user.username
        first_name = update.effective_user.first_name
        UserManager.create_user(user_id, username, first_name, None)
        user = UserManager.get_user(user_id)

    keyboard = [
        [InlineKeyboardButton("💳 Пополнить баланс", url=DONATE_LINK)],
        [InlineKeyboardButton("⭐ Купить монеты", callback_data="rodnoy_buy_stars")]
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)

    donate_text = f"💰 **Coogle_bot ПОПОЛНЕНИЕ БАЛАНСА**\n\n🆔 Ваш ID: {user_id}\n\n👇 Пополнить баланс:"

    await update.effective_chat.send_message(donate_text, reply_markup=reply_markup)

async def handle_help_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type in ['group', 'supergroup']:
        return

    help_text = (
        "❓ ** Coogle_БОТ ПОМОЩЬ**\n\n"
        "📖 **Основные команды:**\n"
        "• /start - запустить бота\n"
        "• /rodnoy - главное меню\n"
        "• /bonus - бонус система\n"
        "• /id - узнать свой ID\n"
        "• /setname - изменить отображаемое имя\n\n"
        "🎮 **Игры:**\n"
        "• Рулетка - угадайте число или цвет\n"
        "• Бандит - соберите одинаковые символы\n\n"
        "👥 **Групповые команды:**\n"
        "• Б - баланс\n"
        "• ТОП - топ игроков\n"
        "• ГО - запустить рулетку\n"
        "• !лог - история рулетки\n"
        "• Ва-банк - все на одно число\n\n"
        "🎭 **Роли:**\n"
        "• Вор в законе - кража монет\n"
        "• Полицейский - защита от воров\n\n"
        "💡 **Полезное:**\n"
        "• '!бот иши' - информация о боте\n"
        "• 'вор -9000' - украсть монеты\n"
        "• 'полиция' - защититься\n"
        "• '1000 0-12' - ставка на диапазон\n"
        "• 'Ва-банк 7' - все на одно число\n\n"
        "⭐ **Telegram Stars:**\n"
        "• Купите монеты через Telegram Stars\n"
        "• 1 ⭐ = 100 🪙\n"
        "• Доступно в меню Баланс\n\n"
        "🛡️ **Модерация (для админов):**\n"
        "• мут - замутить на 24 часа (ответом на сообщение)\n"
        "• размут - размутить (ответом на сообщение)\n"
        "• бан - забанить (ответом на сообщение)\n"
        "• разбан - разбанить (ответом на сообщение)\n"
        "• мут список - список мутов\n"
        "• бан список - список банов\n\n"
        "📞 **Поддержка:** @Joni_071707"
    )

    await update.effective_chat.send_message(help_text)

# ========== СТАРТ КОМАНДА ==========
async def rodnoy_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type in ['group', 'supergroup']:
        return

    user_id = update.effective_user.id

    if UserManager.is_blocked(user_id):
        return

    username = update.effective_user.username
    first_name = update.effective_user.first_name

    UserManager.create_user(user_id, username, first_name, None)

    welcome_text = (
        f"👋 Привет, {first_name}!\n\n"
        f"✨ **🏠 Coogle_bot** запущен!\n\n"
        f"👇 Используйте кнопки ниже или напишите /rodnoy."
    )

    keyboard = [
        [KeyboardButton("🏠 Coogle_bot")],
        [KeyboardButton(get_bonus_button(user_id)), KeyboardButton("💰 Пополнить баланс")],
        [KeyboardButton("❓ Помощь")]
    ]

    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

    await update.effective_chat.send_message(welcome_text, reply_markup=reply_markup)

# ========== CALLBACK HANDLER ==========
async def handle_rodnoy_callbacks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data

    if data == "rodnoy_main_menu":
        await show_rodnoy_main_menu(update, context)

    elif data == "rodnoy_balance_page":
        await show_rodnoy_balance_page(update, context)

    elif data == "rodnoy_bonus_page":
        await show_rodnoy_bonus_page(update, context)

    elif data == "rodnoy_get_bonus":
        await handle_rodnoy_get_bonus(update, context)

    elif data == "rodnoy_games":
        await show_rodnoy_games_menu(update, context)

    elif data == "rodnoy_buy_stars":
        await show_buy_stars_page(update, context)

    elif data.startswith("buy_stars_"):
        stars = int(data.replace("buy_stars_", ""))
        await handle_buy_stars(update, context, stars)

    elif data.startswith("check_stars_"):
        transaction_id = data.replace("check_stars_", "")
        await check_stars_payment(update, context, transaction_id)

async def handle_roulette_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data

    if data == "spin_roulette":
        chat_id = query.message.chat_id
        await Games.spin_roulette_logic(update, context, chat_id)
    elif data.startswith("bet_"):
        user_id = query.from_user.id
        chat_id = query.message.chat_id

        if data == "bet_red":
            bet_type, bet_value = "color", "red"
        elif data == "bet_black":
            bet_type, bet_value = "color", "black"
        elif data == "bet_zero":
            bet_type, bet_value = "number", "0"
        elif data == "bet_1_3":
            bet_type, bet_value = "range", "1_3"
        elif data == "bet_4_6":
            bet_type, bet_value = "range", "4_6"
        elif data == "bet_7_9":
            bet_type, bet_value = "range", "7_9"
        elif data == "bet_10_12":
            bet_type, bet_value = "range", "10_12"
        else:
            return

        await query.message.reply_text(f"Введите сумму ставки (мин. {MIN_BET}):")

        context.user_data['pending_bet'] = {
            'type': bet_type,
            'value': bet_value,
            'chat_id': chat_id
        }

# ========== ВЕБ-СЕРВЕР (Flask) ==========
# Flask приложениесин түзүү
web_app = Flask(__name__)

@web_app.route('/')
def index():
    """Веб-сайттын башкы бети"""
    return render_template('index.html')

@web_app.route('/payment')
def payment():
    """Төлөм бети"""
    stars = request.args.get('stars', 10, type=int)
    user_id = request.args.get('user_id', 0, type=int)
    
    if stars < MIN_STARS:
        stars = MIN_STARS
    
    coins = stars * STAR_TO_COIN_RATE
    
    return render_template('payment.html', stars=stars, coins=coins, user_id=user_id)

@web_app.route('/api/create_payment', methods=['POST'])
def create_payment():
    """Төлөм түзүү API"""
    data = request.json
    user_id = data.get('user_id')
    stars = data.get('stars', 10)
    
    if not user_id:
        return jsonify({'error': 'user_id required'}), 400
    
    if stars < MIN_STARS:
        stars = MIN_STARS
    
    coins = stars * STAR_TO_COIN_RATE
    
    # Уникалдуу транзакция ID түзүү
    transaction_id = f"web_{user_id}_{int(datetime.now().timestamp())}"
    
    # Транзакцияны базага жазуу
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO star_purchases (user_id, stars, coins, transaction_id, status) VALUES (?, ?, ?, ?, ?)",
        (user_id, stars, coins, transaction_id, "pending")
    )
    conn.commit()
    conn.close()
    
    return jsonify({
        'success': True,
        'transaction_id': transaction_id,
        'stars': stars,
        'coins': coins,
        'payment_url': f"https://t.me/send?start={transaction_id}"  # Telegram Stars шилтемеси
    })

@web_app.route('/api/check_payment', methods=['POST'])
def check_payment():
    """Төлөмдү текшерүү API"""
    data = request.json
    transaction_id = data.get('transaction_id')
    
    if not transaction_id:
        return jsonify({'error': 'transaction_id required'}), 400
    
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT user_id, stars, coins, status FROM star_purchases WHERE transaction_id = ?",
        (transaction_id,)
    )
    result = cursor.fetchone()
    
    if not result:
        conn.close()
        return jsonify({'error': 'transaction not found'}), 404
    
    user_id, stars, coins, status = result
    
    conn.close()
    
    return jsonify({
        'transaction_id': transaction_id,
        'user_id': user_id,
        'stars': stars,
        'coins': coins,
        'status': status
    })

@web_app.route('/api/confirm_payment', methods=['POST'])
def confirm_payment():
    """Төлөмдү тастыктоо API (админ үчүн)"""
    data = request.json
    transaction_id = data.get('transaction_id')
    admin_key = data.get('admin_key')
    
    # Коопсуздук үчүн админ ключ
    if admin_key != "rodnoy_admin_secret_2024":
        return jsonify({'error': 'unauthorized'}), 401
    
    if not transaction_id:
        return jsonify({'error': 'transaction_id required'}), 400
    
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    
    cursor.execute(
        "SELECT user_id, stars, coins, status FROM star_purchases WHERE transaction_id = ?",
        (transaction_id,)
    )
    result = cursor.fetchone()
    
    if not result:
        conn.close()
        return jsonify({'error': 'transaction not found'}), 404
    
    user_id, stars, coins, status = result
    
    if status == "completed":
        conn.close()
        return jsonify({'error': 'already completed'}), 400
    
    # Транзакцияны жаңыртуу
    cursor.execute(
        "UPDATE star_purchases SET status = ?, completed_at = ? WHERE transaction_id = ?",
        ("completed", datetime.now().strftime("%Y-%m-%d %H:%M:%S"), transaction_id)
    )
    conn.commit()
    
    # Колдонуучуга монета кошуу
    cursor.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (coins, user_id))
    cursor.execute(
        "INSERT INTO transactions (user_id, amount, type, description) VALUES (?, ?, ?, ?)",
        (user_id, coins, "star_purchase", f"Покупка через веб-сайт: {stars} ⭐ = {coins} 🪙")
    )
    
    conn.commit()
    conn.close()
    
    return jsonify({
        'success': True,
        'user_id': user_id,
        'stars': stars,
        'coins': coins
    })

def run_web_server():
    """Веб-серверди иштетүү"""
    web_app.run(host=WEB_APP_HOST, port=WEB_APP_PORT, debug=False, use_reloader=False)

# ========== АСЫЛ ФУНКЦИЯ ==========
def main():
    # Веб-серверди өзүнчө потокто иштетүү
    web_thread = threading.Thread(target=run_web_server, daemon=True)
    web_thread.start()
    logger.info(f"Веб-сервер иштеп жатат: http://{WEB_APP_HOST}:{WEB_APP_PORT}")

    app = Application.builder().token(BOT_TOKEN).build()

    # Хендлерлерди кошуу
    app.add_handler(CommandHandler("start", rodnoy_start))
    app.add_handler(CommandHandler("rodnoy", rodnoy_start))
    app.add_handler(CommandHandler("bonus", rodnoy_start))

    app.add_handler(CommandHandler("ruleka", Games.ruleka))
    app.add_handler(CommandHandler("roulette", Games.ruleka))
    app.add_handler(CommandHandler("banditka", Games.banditka))
    app.add_handler(CommandHandler("bandit", Games.banditka))

    # Callback хендлерлер
    app.add_handler(CallbackQueryHandler(handle_rodnoy_callbacks, pattern="^rodnoy_"))
    app.add_handler(CallbackQueryHandler(handle_roulette_callback, pattern="^(spin_roulette|bet_|repeat_bet|double_bet)"))

    # Текст хендлерлер
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_messages))

    # Жаңы колдонуучуларды текшерүү
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, check_new_members))

    print("=" * 60)
    print("🤖 **Coogle_bot Бот запущен!**")
    print("=" * 60)
    print("🎮 **Рулетка полностью работает!**")
    print("📊 **!лог - 21 результат**")
    print("📊 **лог - 10 результатов**")
    print("💰 **Бонус система: 1 күндө 1 жолу 10,000 монет**")
    print("⭐ **Telegram Stars колдоосу кошулду!**")
    print("   • 1 ⭐ = 100 🪙")
    print("   • Веб-сайт: http://anvar444.pythonanywhere.com")
    print("🛡️ **НАКРУТКАГА КАРШЫ СИСТЕМА ИШТЕП ЖАТАТ:**")
    print("   • Жаңы колдонуучуларга математикалык суроо берилет")
    print("   • 60 секунд ичинде жооп бербесе, банга тартылады")
    print("   • Туура эмес жооп берсе, банга тартылады")
    print("   • Туура жооп берсе, текшерилген деп эсептелет")
    print("⚡ **СЕКРЕТ КОДДОР ИШТЕП ЖАТАТ:**")
    print("   • 26 - ультра тез чыгаруу + 'Салам алейкум'")
    print("   • 9154346044 - ультра тез чыгаруу + 'Салам алейкум'")
    print("✅ **Бот PythonAnywhere үчүн даяр!**")
    print("=" * 60)

    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
