# Telegram alerts: setup from your iPhone (about 10 minutes, free)

The bot runs on **GitHub Actions** (free for public repos) every 5 minutes and messages you on **Telegram**.
You get alerts even when your phone is locked and the app is closed.

## 1. Create your bot (Telegram app)
1. Search for **@BotFather** (the one with the blue tick) and open it.
2. Send `/newbot`. Choose a name (e.g. `PSX Pulse`) and a username ending in `bot` (e.g. `moazzam_psx_bot`).
3. BotFather replies with a **token** that looks like `123456789:AAH...`. Copy it.
   Keep it secret: anyone who has it can control your bot.
4. Open your new bot (tap the `t.me/...` link) and press **Start**, or send `hi`.

## 2. Save the token in GitHub (Safari)
1. Go to your repo: **github.com/Moazzam-DS/Dash_Linkedin**.
2. Tap **Settings → Secrets and variables → Actions → New repository secret**.
   (On a phone, Settings is in the top menu. If you can't see it, tap the **⋯** button or switch Safari to **Request Desktop Website**.)
3. Name: `TELEGRAM_TOKEN`. Value: paste the token. Tap **Add secret**.

## 3. Find your chat ID
1. In the repo, tap **Actions → PSX Telegram alerts → Run workflow**.
2. Set **mode** to `chatid` and tap **Run workflow**.
3. In about a minute, the bot messages you on Telegram with your chat ID.
4. Add a second secret the same way: Name `TELEGRAM_CHAT_ID`, Value: that number.

## 4. Test it
**Actions → PSX Telegram alerts → Run workflow**, choose mode `test`.
You should get "✅ PSX Pulse bot is connected!", showing how many prices loaded and whether the news feeds work.

From then on it runs by itself every 5 minutes. No need to keep anything open.

## What you'll receive
| Alert | When |
|---|---|
| 📰 High-impact news | Any time, usually 5–20 min after it's published, with the expected market move and the sectors affected |
| 🟢 Buy call | Market hours, when a stock in your watchlist enters its buying range (price, target, stop-loss, reasons) |
| 🔻 Sell call | When a stock becomes overstretched, or hits the target or stop-loss of an earlier buy call |
| 🌅 / 🌇 Summaries | Before the open (~9:00) and after the close (~15:45; Fri ~16:45) on weekdays |

## Commands (send them to your bot)
`/list` · `/add OGDC LUCK` · `/remove OGDC` · `/reset` · `/status` · `/help`
The bot only checks messages when it runs, so replies can take a few minutes.
It ignores everyone except your chat ID.

## Good to know
- GitHub's timer is "best effort": runs are often 5–15 minutes late, so alerts aren't instant.
- If **Prices loaded** in the test message shows ⚠️, the PSX site may be blocking GitHub's servers. Let me know and we'll switch to another price source.
- GitHub pauses timed workflows if a repo has **no activity for 60 days**. If alerts stop, open **Actions** and tap **Enable workflow**.
- To stop alerts: **Actions → PSX Telegram alerts → ⋯ → Disable workflow**.
- Signals and news impact are automatic estimates, **not financial advice**.
