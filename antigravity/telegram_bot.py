#!/usr/bin/env python3
import os
import sys
import logging
import asyncio
from typing import Optional
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, MessageHandler, filters

# Setup basic logging to a file in the home directory
LOG_FILE = os.path.expanduser("~/.antigravity_memory/telegram_bot.log")
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

def get_config_paths():
    paths = [
        "/etc/antigravity/telegram.env",
        "/home/fedux/.antigravity_memory/telegram.env"
    ]
    user = os.environ.get("SUDO_USER") or os.environ.get("USER")
    if user and user not in ["root", "fedux"]:
        home = os.path.expanduser(f"~{user}")
        paths.append(f"{home}/.antigravity_memory/telegram.env")
    return paths

def get_token() -> Optional[str]:
    """Retrieve token from environment or config file."""
    # First check env vars
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if token:
        return token
    
    # Fallback to reading the config file
    for p in get_config_paths():
        logger.info(f"Checking for token at {p}")
        if os.path.isfile(p):
            with open(p, 'r') as f:
                for line in f:
                    if line.startswith("TELEGRAM_BOT_TOKEN="):
                        logger.info(f"Token found at {p}")
                        return line.split("=", 1)[1].strip()
    logger.error("No Telegram token found in any configuration path.")
    return None

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Process incoming messages via Antigravity engine/cli."""
    user_message = update.message.text
    chat_id = update.effective_chat.id
    
    logger.info(f"Received message: {user_message} from chat_id: {chat_id}")
    
    # TODO: Subprocess call to the actual antigravity executable/model 
    # to provide intelligent responses. For now, acknowledge receipt.
    reply = f"Antigravity received your message: {user_message}\n(Integration with core engine logic pending...)"
    await context.bot.send_message(chat_id=chat_id, text=reply)

if __name__ == '__main__':
    token = get_token()
    if not token:
        logger.error(f"Telegram Bot Token not found. Please set TELEGRAM_BOT_TOKEN in ENV or create {CONFIG_FILE} with TELEGRAM_BOT_TOKEN=your_token")
        sys.exit(1)
        
    application = ApplicationBuilder().token(token).build()
    
    # Listen for text messages
    message_handler = MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message)
    application.add_handler(message_handler)
    
    logger.info("Starting Antigravity Telegram Bot...")
    application.run_polling()
