"""`python bot/main.py --test`: sign a test account in and see whether it can join SkyBlock.

Starts one Mineflayer bot the same way the real bot does (js_deps.js, mc_patches.js) on
TEST_VERSION, with no Discord, database or web panel, so the live accounts and the server are
never touched. Microsoft sign-in is by device code: open the printed link and sign in with the
test account. The sign-in is cached under the name below, so later runs skip it."""
import threading
import time

from javascript import On, require

TEST_VERSION = "26.4.1"
_CACHE_NAME = "bumble-test-account"  # only names the saved sign-in, it isn't an email
_STAY_SECONDS = 90  # long enough to catch the "Out of sync" move to Limbo (~43s)


def _say(text: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {text}", flush=True)


def run_test() -> None:
    js = require("./js_deps.js")
    spawned = threading.Event()
    ended = threading.Event()

    def on_code(*args):
        _say(args[-1]["message"])  # the link and code to sign in with; arrives as a dict

    _say(f"Connecting to Hypixel on {TEST_VERSION}")
    bot = js.mineflayer.createBot({
        "host": "mc.hypixel.net", "username": _CACHE_NAME, "auth": "microsoft",
        "version": TEST_VERSION, "hideErrors": False, "onMsaCode": on_code,
    })
    js.applyMcPatches(bot)

    @On(bot, "spawn")
    def on_spawn(this, *args):
        spawned.set()

    @On(bot, "messagestr")
    def on_message(this, message, *args):
        if message and message.strip() and " Mana" not in message:  # skip the action bar
            _say(message)

    @On(bot, "kicked")
    def on_kicked(this, reason, *args):
        _say(f"Kicked: {reason}")

    @On(bot, "error")
    def on_error(this, error, *args):
        _say(f"Error: {error}")

    @On(bot, "end")
    def on_end(this, reason, *args):
        _say(f"Disconnected: {reason}")
        ended.set()

    # Signing in by code takes a while the first time.
    deadline = time.monotonic() + 900
    while not spawned.wait(1):
        if ended.is_set() or time.monotonic() > deadline:
            _say("Test failed: the bot never reached the lobby")
            return

    _say("In the lobby, joining SkyBlock")
    steps = [(5, "/skyblock"), (20, "/locraw"), (_STAY_SECONDS - 3, "/locraw")]
    start = time.monotonic()
    for after, command in steps:
        if ended.wait(max(0, start + after - time.monotonic())):
            break
        bot.chat(command)
    if ended.wait(max(0, start + _STAY_SECONDS - time.monotonic())):
        _say("Test failed: disconnected early")
        return
    _say("Stayed connected for the whole test")
    bot.quit()
