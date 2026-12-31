// Runtime fixes applied to every Mineflayer bot right after createBot() (see main.py). Both
// only matter on 1.20.2+ (where Hypixel re-enters the configuration phase on every server
// switch) and are inert on 1.8.9. Mineflayer's movement packets are fixed separately, in
// patches/mineflayer+<version>.patch (applied by patch-package on npm install).

// Mineflayer's resource pack plugin answers with a uuid-1345 object instead of a UUID
// string, which minecraft-protocol serializes as all zeros. Hypixel's SkyBlock servers
// force a resource pack during configuration and never finish it without a reply for the
// real pack id, so the bot hangs mid-switch forever. Send the string form instead.
function fixResourcePackUuid (bot) {
  const write = bot._client.write.bind(bot._client)
  bot._client.write = (name, params) => {
    if (name === 'resource_pack_receive' && params && params.uuid && typeof params.uuid === 'object') {
      params = { ...params, uuid: params.uuid.toString() }
    }
    return write(name, params)
  }
}

// bot.chat comes from a plugin Mineflayer loads on 'inject_allowed', which fires on a 0ms
// timer after createBot(). We are called from Python in a separate bridge call, so it has
// usually fired already: wrap right away then, and only wait when it has not. Waiting
// unconditionally meant neither chat wrapper was ever installed.
function whenChatReady (bot, wrap) {
  if (typeof bot.chat === 'function') wrap()
  else bot.once('inject_allowed', wrap) // Mineflayer's own listener was registered first
}

// A chat packet sent while the connection is in the configuration phase (mid server switch)
// makes Hypixel close the socket. Hold anything sent then and flush it once back in play.
function queueChatDuringConfiguration (bot) {
  const queue = []
  let chat
  whenChatReady(bot, () => {
    chat = bot.chat.bind(bot)
    bot.chat = (message) => {
      if (bot._client.state === 'play') return chat(message)
      queue.push(message)
    }
  })
  bot._client.on('state', (state) => {
    if (state !== 'play' || queue.length === 0) return
    // Give the respawn that follows a switch a moment to land, then send one message every
    // half second so a backlog doesn't trip Hypixel's command spam limit.
    const flush = () => {
      if (queue.length === 0 || bot._client.state !== 'play') return
      const message = queue.shift()
      // The toggle may have been turned off since this message was held.
      if (bot.chatDisabled && isChatMessage(message)) return flush()
      chat(message)
      setTimeout(flush, 500)
    }
    setTimeout(flush, 1000)
  })
}

// The panel's "game chat" toggle (bot.chatDisabled, set from Python), for when the account is
// muted: drop anything that would be said in a chat channel. Other commands (/g list, /g kick,
// /g mute and so on) still work while muted, so they are let through.
const CHAT_MESSAGE = /^\/(gc|oc|ac|pc|cc|msg|message|tell|w|whisper|r|reply|say|me|shout|gchat|ochat|achat|pchat|(g|guild)\s+(chat|officerchat|oc))(\s|$)/i

function isChatMessage (message) {
  const text = String(message)
  return !text.startsWith('/') || CHAT_MESSAGE.test(text)
}

function dropChatWhenDisabled (bot) {
  whenChatReady(bot, () => {
    const chat = bot.chat.bind(bot)
    bot.chat = (message) => {
      if (bot.chatDisabled && isChatMessage(message)) return
      return chat(message)
    }
  })
}

module.exports = function applyPatches (bot) {
  fixResourcePackUuid(bot)
  queueChatDuringConfiguration(bot)
  dropChatWhenDisabled(bot) // after the queue, so it wraps it and dropped messages are never held
}
