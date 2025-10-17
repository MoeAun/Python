import os
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, CallbackContext
import yt_dlp
import asyncio

# Setup logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# Bot token from environment variable
BOT_TOKEN = os.environ.get("BOT_TOKEN")

class RenderMusicBot:
    def __init__(self):
        self.queues = {}
        self.now_playing = {}
        
        # YouTube DL options for MP3
        self.ydl_opts = {
            'format': 'bestaudio/best',
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
            'outtmpl': '/tmp/%(title)s.%(ext)s',
            'quiet': True,
        }
    
    async def start(self, update: Update, context: CallbackContext):
        """Start command"""
        user = update.effective_user
        await update.message.reply_text(
            f"🎵 **24/7 Music Bot - Render.com**\n\n"
            f"Hello {user.first_name}! Bot is running 24/7 on cloud server\n\n"
            "**Available Commands:**\n"
            "• /mp3 <song> - Download as MP3\n"
            "• /play <song> - Add to queue\n"
            "• /queue - Show queue\n"
            "• /skip - Skip current song\n"
            "• /stop - Stop music\n"
            "• /status - Bot status\n\n"
            "**Examples:**\n"
            "/mp3 Shape of You\n"
            "/play Snowman\n"
            "/queue"
        )
    
    async def mp3(self, update: Update, context: CallbackContext):
        """Download song as MP3"""
        if not context.args:
            await update.message.reply_text("❌ Usage: /mp3 song_name")
            return
        
        song_name = ' '.join(context.args)
        chat_id = update.effective_chat.id
        
        await update.message.reply_text(f"🔍 Searching for: **{song_name}**...")
        
        try:
            # Download MP3 using thread pool
            result = await asyncio.get_event_loop().run_in_executor(
                None, self.download_mp3, song_name
            )
            
            if not result:
                await update.message.reply_text("❌ Song not found or download failed")
                return
            
            file_path, title, duration = result
            
            # Check file size
            file_size = os.path.getsize(file_path) / (1024 * 1024)  # MB
            
            if file_size > 50:
                await update.message.reply_text(
                    f"❌ File too large ({file_size:.1f}MB)\n"
                    "Try a different song or shorter version"
                )
                os.remove(file_path)
                return
            
            # Send MP3 file
            await update.message.reply_text(f"📤 Uploading: **{title}**...")
            
            with open(file_path, 'rb') as audio_file:
                await update.message.reply_audio(
                    audio=audio_file,
                    title=title,
                    performer="YouTube",
                    duration=duration,
                    caption=f"🎵 {title}\n💾 {file_size:.1f}MB\n⚡ Powered by Render.com"
                )
            
            await update.message.reply_text(f"✅ **Download Complete!**\n\n🎵 {title}")
            
            # Clean up
            try:
                os.remove(file_path)
            except:
                pass
                
        except Exception as e:
            await update.message.reply_text("❌ Download failed. Please try again.")
            logging.error(f"MP3 error: {e}")
    
    def download_mp3(self, query):
        """Download MP3 (blocking function)"""
        try:
            with yt_dlp.YoutubeDL(self.ydl_opts) as ydl:
                info = ydl.extract_info(f"ytsearch1:{query}", download=True)
                
                if 'entries' in info:
                    video = info['entries'][0]
                    title = video.get('title', 'Unknown')
                    duration = video.get('duration', 0)
                    
                    file_path = f"/tmp/{title}.mp3"
                    
                    if os.path.exists(file_path):
                        return (file_path, title, duration)
            
            return None
            
        except Exception as e:
            logging.error(f"Download error: {e}")
            return None
    
    async def play(self, update: Update, context: CallbackContext):
        """Add song to queue"""
        if not context.args:
            await update.message.reply_text("❌ Usage: /play song_name")
            return
        
        song_name = ' '.join(context.args)
        chat_id = update.effective_chat.id
        
        # Add to queue
        if chat_id not in self.queues:
            self.queues[chat_id] = []
        
        self.queues[chat_id].append(song_name)
        position = len(self.queues[chat_id])
        
        response = (
            f"✅ **Added to Queue**\n\n"
            f"🎵 **Song:** {song_name}\n"
            f"📍 **Position:** {position}\n\n"
            f"Use /queue to see all songs"
        )
        
        await update.message.reply_text(response)
        
        # Auto start if first song
        if position == 1:
            await self.start_playback(chat_id, update)
    
    async def start_playback(self, chat_id, update):
        """Start playback simulation"""
        try:
            if not self.queues.get(chat_id):
                return
            
            current_song = self.queues[chat_id][0]
            self.now_playing[chat_id] = current_song
            
            await update.message.reply_text(
                f"🎵 **Now Playing**\n\n"
                f"**{current_song}**\n\n"
                f"⏳ Streaming for 2 minutes...\n"
                f"Use /skip for next song"
            )
            
            # Simulate playback (2 minutes)
            await asyncio.sleep(120)
            
            # Play next song
            if chat_id in self.queues and self.queues[chat_id]:
                self.queues[chat_id].pop(0)
                if self.queues[chat_id]:
                    await self.start_playback(chat_id, update)
                else:
                    self.now_playing.pop(chat_id, None)
                    await update.message.reply_text("🎵 Queue finished")
            else:
                self.now_playing.pop(chat_id, None)
                
        except Exception as e:
            logging.error(f"Playback error: {e}")
    
    async def skip(self, update: Update, context: CallbackContext):
        """Skip current song"""
        chat_id = update.effective_chat.id
        
        if chat_id not in self.now_playing:
            await update.message.reply_text("❌ Nothing playing")
            return
        
        current = self.now_playing[chat_id]
        
        if chat_id in self.queues and self.queues[chat_id]:
            self.queues[chat_id].pop(0)
            if self.queues[chat_id]:
                await update.message.reply_text(f"⏭️ Skipped: {current}")
                await self.start_playback(chat_id, update)
            else:
                self.now_playing.pop(chat_id, None)
                await update.message.reply_text(f"⏭️ Skipped: {current}\n\nQueue empty")
        else:
            self.now_playing.pop(chat_id, None)
            await update.message.reply_text(f"⏭️ Skipped: {current}")
    
    async def stop(self, update: Update, context: CallbackContext):
        """Stop music"""
        chat_id = update.effective_chat.id
        self.queues.pop(chat_id, None)
        self.now_playing.pop(chat_id, None)
        await update.message.reply_text("⏹️ Stopped all music and cleared queue")
    
    async def queue(self, update: Update, context: CallbackContext):
        """Show queue"""
        chat_id = update.effective_chat.id
        
        if chat_id not in self.queues or not self.queues[chat_id]:
            await update.message.reply_text("📭 Queue is empty")
            return
        
        text = "📋 **Current Queue**\n\n"
        
        if chat_id in self.now_playing:
            text += f"🎵 **Now Playing:** {self.now_playing[chat_id]}\n\n"
        
        for i, song in enumerate(self.queues[chat_id][:10], 1):
            text += f"{i}. {song}\n"
        
        total = len(self.queues[chat_id])
        if total > 10:
            text += f"\n... and {total-10} more songs"
        
        text += f"\n**Total:** {total} songs"
        
        await update.message.reply_text(text, parse_mode='Markdown')
    
    async def status(self, update: Update, context: CallbackContext):
        """Bot status"""
        chat_id = update.effective_chat.id
        
        status_text = (
            "🤖 **Bot Status - Render.com**\n\n"
            "• **Host:** Render.com (24/7)\n"
            "• **MP3 Downloads:** ✅ Available\n"
            "• **Queue System:** ✅ Working\n"
            "• **Uptime:** Always Online\n"
            "• **Server:** Cloud Hosted\n\n"
        )
        
        if chat_id in self.now_playing:
            status_text += f"• **Now Playing:** {self.now_playing[chat_id]}\n"
        
        if chat_id in self.queues:
            status_text += f"• **Queued Songs:** {len(self.queues[chat_id])}\n"
        
        await update.message.reply_text(status_text, parse_mode='Markdown')

def main():
    """Main function to start the bot"""
    if not BOT_TOKEN:
        logging.error("❌ BOT_TOKEN environment variable not set!")
        return
    
    logging.info("🎵 Starting Render Music Bot...")
    
    bot = RenderMusicBot()
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Add command handlers
    application.add_handler(CommandHandler("start", bot.start))
    application.add_handler(CommandHandler("mp3", bot.mp3))
    application.add_handler(CommandHandler("play", bot.play))
    application.add_handler(CommandHandler("skip", bot.skip))
    application.add_handler(CommandHandler("stop", bot.stop))
    application.add_handler(CommandHandler("queue", bot.queue))
    application.add_handler(CommandHandler("status", bot.status))
    
    logging.info("✅ Bot initialized successfully!")
    logging.info("🚀 Starting polling on Render.com...")
    
    # Start the bot
    application.run_polling()

if __name__ == "__main__":
    main()