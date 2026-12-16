import asyncio, os, sys, logging, sqlite3, base64, re
from datetime import datetime, timezone, timedelta
from pathlib import Path
from dotenv import load_dotenv
from telethon import TelegramClient, events, utils
from telethon.sessions import StringSession
try:
    from telethon.tl.types import KeyboardButtonCallback
except ImportError:
    from telethon.tl.types import InlineButtonTypeCallback as KeyboardButtonCallback
from telethon.errors import FloodWaitError
from cloud_db import CloudDB
from solver import solve
from protocol import task_id, deadline, format_answer, feedback, requires_answer, open_game_titles
load_dotenv(); os.umask(0o077)
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
logging.getLogger('telethon').setLevel(logging.WARNING)
Path('data').mkdir(exist_ok=True)
BOT='tdsiitmbot'

def client():
    session = StringSession(os.environ['TG_SESSION']) if os.getenv('TG_SESSION') else 'data/account'
    return TelegramClient(session,int(os.environ['TG_API_ID']),os.environ['TG_API_HASH'])

async def main():
    c=client(); mode=sys.argv[1] if len(sys.argv)>1 else 'listen'
    if mode=='login':
        await c.start(); print('Authenticated successfully.'); await c.disconnect(); return
    await c.connect()
    if not await c.is_user_authorized():
        await c.disconnect(); raise SystemExit('Run login first.')
    jobs=[]; db=None
    try:
        if mode=='export-session':
            print(StringSession.save(c.session)); return
        if mode=='groups':
            async for d in c.iter_dialogs():
                if d.is_group: print(d.id,d.name)
            return
        bot=await c.get_entity(BOT)
        if not getattr(bot,'bot',False): raise RuntimeError('Expected Telegram bot')
        if mode in ('test','notifications'):
            await c.send_message(bot, '/test_agent' if mode=='test' else '/notifications on'); return
        if mode!='listen': raise SystemExit('Unknown command')
        bid=utils.get_peer_id(bot); group=os.getenv('P2_GROUP_ID','').strip(); gid=int(group) if group else None
        auto=os.getenv('AUTO_REPLY','false').lower()=='true'
        cloud=bool(os.getenv('DATABASE_URL'))
        if cloud:
            db=CloudDB()
        else:
            db=sqlite3.connect('data/tasks.sqlite3'); db.row_factory=sqlite3.Row
            db.execute('CREATE TABLE IF NOT EXISTS tasks (chat INTEGER,msg INTEGER,status TEXT,PRIMARY KEY(chat,msg))')
            cols={r[1] for r in db.execute('PRAGMA table_info(tasks)')}
            for name,typ in [('answer','TEXT'),('out_id','INTEGER'),('attempts','INTEGER DEFAULT 0'),('tid','TEXT')]:
                if name not in cols: db.execute(f'ALTER TABLE tasks ADD COLUMN {name} {typ}')
            db.execute('CREATE TABLE IF NOT EXISTS history(chat INTEGER,msg INTEGER,text TEXT,PRIMARY KEY(chat,msg))')
            db.execute('CREATE TABLE IF NOT EXISTS games(title TEXT PRIMARY KEY)'); db.commit()
        db.execute('CREATE TABLE IF NOT EXISTS game_navigation(title TEXT PRIMARY KEY, last_open BIGINT NOT NULL)'); db.commit()
        lock=asyncio.Lock()
        navigation_blocked_until=0
        def remember(chat,msg,text):
            db.execute('INSERT OR REPLACE INTO history VALUES(?,?,?)',(chat,msg,text[:5000])); db.execute('DELETE FROM history WHERE chat=? AND msg NOT IN (SELECT msg FROM history WHERE chat=? ORDER BY msg DESC LIMIT 30)',(chat,chat)); db.commit()
        def status(chat,msg,state):
            db.execute('UPDATE tasks SET status=? WHERE chat=? AND msg=?',(state,chat,msg)); db.commit(); logging.info('Task %s: %s',msg,state)
        async def process(chat,m,retry_note=None,recovery=False):
            task=m.raw_text or ''
            if chat != bid or not requires_answer(task):
                logging.info('Message %s ignored: no authorized submission command',m.id); return
            end=deadline(task,m.date)
            row=db.execute('SELECT * FROM tasks WHERE chat=? AND msg=?',(chat,m.id)).fetchone()
            if row and not retry_note and not (recovery and row['status'] in ('failed','processing','preview') and (row['status']!='preview' or auto)): return
            if end and datetime.now(timezone.utc)>=end: return
            tid=task_id(task)
            if tid and db.execute("SELECT msg FROM tasks WHERE chat=? AND tid=? AND msg!=? AND status IN ('sending','sent','accepted','send_uncertain')",(chat,tid,m.id)).fetchone(): return
            if recovery and not end: return
            if row and (row['attempts'] or 0)>=max(1,int(os.getenv('MAX_ATTEMPTS','2'))): return
            db.execute('INSERT OR IGNORE INTO tasks(chat,msg,status,tid) VALUES(?,?,?,?)',(chat,m.id,'processing',task_id(task))); db.commit()
            status(chat,m.id,'processing')
            try:
                files={}
                if m.file:
                    if (m.file.size or 0)>8_000_000: raise ValueError('Attachment too large')
                    name=re.sub(r'[^\w. -]','_',m.file.name or 'attachment.bin')[:100]
                    data=await m.download_media(file=bytes)
                    if data and len(data)<=8_000_000: files[name]=base64.b64encode(data).decode()
                context=[r['text'] for r in db.execute('SELECT text FROM history WHERE chat=? AND msg!=? ORDER BY msg DESC LIMIT 8',(chat,m.id))][::-1]
                if retry_note: context.append('Previous answer rejected: '+str(row['answer'])+'; feedback: '+retry_note+'; compute a different verified answer.')
                answer=await asyncio.to_thread(solve,task,files,context)
                if answer is None: status(chat,m.id,'ignored'); return
                answer=format_answer(task,answer)
                if retry_note and answer==row['answer']: status(chat,m.id,'retry_unchanged'); return
                if end and datetime.now(timezone.utc)>=end: status(chat,m.id,'expired'); return
                if not auto:
                    print('DRY RUN answer:',answer,flush=True); status(chat,m.id,'preview'); return
                # Persist before sending; ambiguous sends are not automatically repeated.
                db.execute('UPDATE tasks SET status=?,answer=?,attempts=attempts+1 WHERE chat=? AND msg=?',('sending',answer,chat,m.id)); db.commit()
                sent=await c.send_message(chat,answer,parse_mode=None,link_preview=False,reply_to=m.id)
                db.execute('UPDATE tasks SET out_id=? WHERE chat=? AND msg=?',(sent.id,chat,m.id)); db.commit(); status(chat,m.id,'sent')
            except Exception as exc:
                logging.warning('Task %s failed: %s',m.id,type(exc).__name__)
                state=db.execute('SELECT status FROM tasks WHERE chat=? AND msg=?',(chat,m.id)).fetchone()['status']
                status(chat,m.id,'send_uncertain' if state=='sending' else 'failed')
        async def scan_games(message):
            nonlocal navigation_blocked_until
            text=message.raw_text or '' 
            from protocol import game_titles
            for title in game_titles(text):
                if not db.execute('SELECT title FROM games WHERE title=?',(title,)).fetchone():
                    db.execute('INSERT OR IGNORE INTO games(title) VALUES(?)',(title,)); db.commit()
                    logging.info('New game listing: %s',title)
            # Recover actual command-bearing messages; a summary alone is not a task.
            await recover_messages()
            if not auto or os.getenv('OPEN_GAME_BUTTONS','true').lower()!='true': return
            eligible=set(open_game_titles(text))
            now=int(datetime.now(timezone.utc).timestamp())
            if now<navigation_blocked_until: return
            cooldown=max(300,int(os.getenv('GAME_OPEN_COOLDOWN_SECONDS','900')))
            for buttons in message.buttons or []:
                for button in buttons:
                    label=button.text.strip()
                    if not label.startswith('Open ') or label[5:].strip() not in eligible: continue
                    if not isinstance(button.button,KeyboardButtonCallback): continue
                    title=label[5:].strip()
                    row=db.execute('SELECT last_open FROM game_navigation WHERE title=?',(title,)).fetchone()
                    if row and now-row['last_open']<cooldown: continue
                    # Save before the callback; a timeout may still mean it was delivered.
                    db.execute('INSERT INTO game_navigation(title,last_open) VALUES(?,?) ON CONFLICT(title) DO UPDATE SET last_open=excluded.last_open',(title,now)); db.commit()
                    try:
                        logging.info('Opening game: %s',title)
                        await asyncio.wait_for(button.click(),timeout=20)
                    except FloodWaitError as exc:
                        navigation_blocked_until=now+max(1,exc.seconds)
                        logging.warning('Game navigation rate limited for %s seconds',exc.seconds)
                    except Exception as exc:
                        logging.warning('Game navigation failed: %s',type(exc).__name__)
                    # A callback may edit this listing; let the normal event handler
                    # process the new question before opening another game.
                    return
        @c.on(events.MessageEdited(incoming=True))
        @c.on(events.NewMessage(incoming=True))
        async def receive(event):
            chat=event.chat_id
            if chat not in (bid,gid) or chat is None: return
            m=event.message; text=m.raw_text or ''
            async with lock:
                remember(chat,m.id,text)
                if chat==bid:
                    f=feedback(text)
                    if f:
                        # Only act on feedback explicitly threaded to a recorded submission.
                        row=db.execute('SELECT * FROM tasks WHERE chat=? AND out_id=? AND status=?',(chat,m.reply_to_msg_id,'sent')).fetchone() if m.reply_to_msg_id else None
                        if row:
                            status(chat,row['msg'],f)
                            if f=='rejected':
                                original=await c.get_messages(bot,ids=row['msg'])
                                if original and deadline(original.raw_text,original.date): await process(chat,original,text)
                        else: logging.info('Uncorrelated feedback; no automatic retry')
                        return
                    if text.lstrip().startswith('TDS ') and 'Total marks earned:' in text:
                        logging.info('Games summary received'); await scan_games(m); return
                else:
                    return  # group is read-only in command-only mode
                logging.info('Allowed message chat=%s id=%s',chat,m.id)
                await process(chat,m)
        async def recover_messages():
            messages=[m async for m in c.iter_messages(bot,limit=50)]
            submitted=set()
            replied=set()
            for m in messages:
                if m.out:
                    match=re.match(r'^/answer\s+([\w-]+)\s+\S',m.raw_text or '')
                    if match: submitted.add(match.group(1))
                    if m.reply_to_msg_id and re.match(r'^/(?:answer|test_agent)\s+',m.raw_text or ''): replied.add(m.reply_to_msg_id)
            for m in reversed(messages):
                if not m.out and m.id not in replied and task_id(m.raw_text or '') not in submitted and requires_answer(m.raw_text or ''):
                    await process(bid,m,recovery=True)
        async def recover():
            async with lock:
                await recover_messages()
        async def poll():
            interval=max(300,int(os.getenv('GAMES_INTERVAL_SECONDS','300')))
            while True:
                try:
                    if auto and os.getenv('CHECK_GAMES','false').lower()=='true': await c.send_message(bot,'/games')
                except Exception as exc: logging.warning('Games poll failed: %s',type(exc).__name__)
                await asyncio.sleep(interval)
        print('Listening to approved chats. Auto reply='+str(auto),flush=True)
        await c.catch_up(); jobs=[asyncio.create_task(recover()),asyncio.create_task(poll())]
        if os.getenv('RENDER'):
            import cloud_health
            cloud_health.ready.set()
        await c.run_until_disconnected()
    finally:
        for job in jobs: job.cancel()
        if jobs: await asyncio.gather(*jobs,return_exceptions=True)
        if db is not None: db.close()
        await c.disconnect()
if __name__=='__main__': asyncio.run(main())
