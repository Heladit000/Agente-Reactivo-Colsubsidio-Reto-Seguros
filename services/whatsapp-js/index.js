require("dotenv").config();

const { Client, LocalAuth } = require("whatsapp-web.js");
const express = require("express");
const axios = require("axios");
const qrcode = require("qrcode-terminal");
const fs = require("fs");
const path = require("path");

const AGENT_URL = process.env.AGENT_URL || "http://localhost:8000";
const PORT = parseInt(process.env.PORT || "8001", 10);
const FAKED_MODE = (process.env.FAKED_MODE || "false").toLowerCase() === "true";

const app = express();
app.use(express.json());
app.use((req, res, next) => {
    res.header("Access-Control-Allow-Origin", "*");
    res.header("Access-Control-Allow-Headers", "Content-Type");
    if (req.method === "OPTIONS") return res.sendStatus(200);
    next();
});

let client = null;
let ready = false;
let qrImagePath = path.join(__dirname, "whatsapp_qr.png");
let pendingQueue = [];
const processedMessages = new Set();

// WhatsApp can use different internal IDs for the same contact: the ID used
// when sending (e.g. "573176840751@c.us") may differ from the ID used when
// receiving (e.g. "207747568144627@c.us"). This map resolves internal IDs
// back to the original normalized phone number.
const internalIdToPhone = new Map(); // "207747568144627" → "573176840751"

if (!FAKED_MODE) {
    client = new Client({
        authStrategy: new LocalAuth({ dataPath: path.join(__dirname, "whatsapp_session") }),
        puppeteer: {
            headless: (process.env.WHATSAPP_HEADLESS || "false") === "true",
            args: ["--no-sandbox", "--disable-setuid-sandbox"],
        },
    });

    client.on("qr", async (qr) => {
        console.log("[WhatsApp] QR code received — scan with your phone:");
        qrcode.generate(qr, { small: true });
        try {
            const page = await client.pupPage;
            if (page) {
                await page.screenshot({ path: qrImagePath });
                console.log(`[WhatsApp] QR saved to ${qrImagePath}`);
            }
        } catch (e) {
            console.log("[WhatsApp] Could not save QR screenshot (headless may be off)");
        }
    });

    client.on("authenticated", () => {
        console.log("[WhatsApp] Authenticated successfully");
    });

    client.on("auth_failure", (msg) => {
        console.error("[WhatsApp] Auth failure:", msg);
    });

    client.on("ready", () => {
        ready = true;
        console.log("[WhatsApp] Client ready — listening for messages");
        processPendingQueue();
    });

    client.on("disconnected", (reason) => {
        ready = false;
        console.log("[WhatsApp] Disconnected:", reason);
        console.log("[WhatsApp] Reconnecting in 5s...");
        setTimeout(() => {
            if (client) client.initialize();
        }, 5000);
    });

    client.on("message", async (msg) => {
        if (msg.from === "status@broadcast") return;
        if (msg.isStatus) return;
        if (msg.isGroupMsg) return;

        // Resolve the real phone number. WhatsApp can use an internal ID
        // different from the phone — check our send→receive mapping first.
        let rawId = msg.from.replace(/@.*$/, "");
        let phone = internalIdToPhone.get(rawId) || rawId;
        let contactName = null;

        try {
            const contact = await msg.getContact();
            const rawContactNumber = contact?.number || "(none)";

            // ---------------------------------------------------------------
            // DIAGNOSTIC: dump all available identifiers from msg and contact
            // to find where the real phone number lives.
            // ---------------------------------------------------------------
            console.log(`[WhatsApp] INCOMING_MSG.from=${msg.from}`);
            console.log(`[WhatsApp] INCOMING_MSG.to=${msg.to}`);
            console.log(`[WhatsApp] INCOMING_MSG.author=${msg.author}`);
            console.log(`[WhatsApp] INCOMING_MSG._data.from=${JSON.stringify(msg._data?.from)}`);
            console.log(`[WhatsApp] INCOMING_MSG._data.to=${JSON.stringify(msg._data?.to)}`);
            console.log(`[WhatsApp] INCOMING_MSG._data.author=${JSON.stringify(msg._data?.author)}`);
            console.log(`[WhatsApp] INCOMING_MSG._data.notifyName=${msg._data?.notifyName}`);
            console.log(`[WhatsApp] CONTACT.number=${contact?.number}`);
            console.log(`[WhatsApp] CONTACT.id=${JSON.stringify(contact?.id)}`);
            console.log(`[WhatsApp] CONTACT.id.user=${contact?.id?.user}`);
            console.log(`[WhatsApp] CONTACT.id._serialized=${contact?.id?._serialized}`);
            console.log(`[WhatsApp] CONTACT.isMe=${contact?.isMe}`);
            console.log(`[WhatsApp] CONTACT.isUser=${contact?.isUser}`);
            console.log(`[WhatsApp] CONTACT.isBusiness=${contact?.isBusiness}`);
            console.log(`[WhatsApp] CONTACT.isEnterprise=${contact?.isEnterprise}`);
            console.log(`[WhatsApp] CONTACT.isGroup=${contact?.isGroup}`);
            console.log(`[WhatsApp] CONTACT.isWAContact=${contact?.isWAContact}`);
            console.log(`[WhatsApp] CONTACT.isMyContact=${contact?.isMyContact}`);
            // Try getting the chat to see if it has additional info
            let chat = null;
            try {
                chat = await msg.getChat();
                console.log(`[WhatsApp] CHAT.id=${JSON.stringify(chat?.id)}`);
                console.log(`[WhatsApp] CHAT.name=${chat?.name}`);
                console.log(`[WhatsApp] CHAT.id.user=${chat?.id?.user}`);
                console.log(`[WhatsApp] CHAT.id._serialized=${chat?.id?._serialized}`);
            } catch (ce) {
                console.log(`[WhatsApp] getChat failed: ${ce.message}`);
            }
            // ---------------------------------------------------------------

            console.log(`[WhatsApp] rawId=${rawId} contact.number=${rawContactNumber} mappedTo=${phone}`);

            // WhatsApp hides the real phone behind contact.number for linked
            // devices (@lid suffix). The real phone lives at contact.id.user.
            // Example: contact.number="207747568144627" but
            //          contact.id.user="573176840751" (the actual phone).
            if (contact && contact.id && contact.id.user && /^\d{10,15}$/.test(contact.id.user)) {
                phone = contact.id.user;
                console.log(`[WhatsApp] Resolved real phone from contact.id.user: ${phone}`);
            } else if (contact && contact.number && /^\d{10,15}$/.test(contact.number)) {
                phone = contact.number;
                console.log(`[WhatsApp] Using contact.number: ${phone}`);
            }
            // If not resolved yet, check if the internal ID maps to a known phone
            if (phone === rawId && rawId.length > 15) {
                // Long ID, likely internal. Check msg._data for real phone.
                if (msg._data && msg._data.author) {
                    const authorPhone = String(msg._data.author).replace(/@.*$/, "");
                    if (/^\d{10,15}$/.test(authorPhone)) {
                        phone = authorPhone;
                        // Also record the mapping for future messages
                        internalIdToPhone.set(rawId, authorPhone);
                        console.log(`[WhatsApp] Resolved via author: ${rawId} → ${phone}`);
                    }
                }
            }

            contactName = contact?.name ||
                contact?.pushname ||
                contact?.verifiedName ||
                (msg._data && msg._data.notifyName) ||
                null;
        } catch (e) {
            console.log(`[WhatsApp] getContact failed: ${e.message}`);
        }

        // If still using an internal ID (longer than 15 chars), log warning
        if (phone === rawId && rawId.length > 15) {
            console.log(`[WhatsApp] WARN: Could not resolve phone from internal ID ${rawId}`);
        }

        const body = msg.body.trim();
        const mid = `${phone}-${body.slice(0, 60)}`;

        if (!body || processedMessages.has(mid)) return;
        processedMessages.add(mid);

        console.log(`[WhatsApp] ← ${phone}${contactName ? ' (' + contactName + ')' : ''}: ${body.slice(0, 80)}`);

        try {
            await forwardToAgent(phone, body, msg, contactName, "whatsapp");
        } catch (err) {
            console.error(`[WhatsApp] Error forwarding message:`, err.message);
            pendingQueue.push({ phone, message: body, msgRef: msg, contactName });
        }
    });

    client.initialize().catch((err) => {
        console.error("[WhatsApp] Init error:", err.message);
    });
}

function normalizePhone(raw) {
    if (!raw) return raw;
    // Strip all non-digit characters
    return raw.replace(/\D/g, "");
}

async function forwardToAgent(identifier, message, msgRef, contactName, channel) {
    let userId = identifier;
    let replyChatId = msgRef ? msgRef.from : null;

    try {
        const normalized = normalizePhone(identifier);
        const payload = {
            phone_number: normalized,
            channel: channel,
        };
        if (contactName) payload.name = contactName;

        const r = await axios.post(`${AGENT_URL}/api/users`, payload, { timeout: 30000 });
        userId = r.data.user_id || identifier;
    } catch (e) {
        // continue with identifier as user_id
    }

    let lastError = null;
    for (let attempt = 1; attempt <= 3; attempt++) {
      try {
        const r = await axios.post(
          `${AGENT_URL}/api/chat/${userId}`,
          { message, channel },
          { timeout: 120000 }
        );
        const responseText = r.data.response || "";
        if (responseText && ready && client && replyChatId) {
          await client.sendMessage(replyChatId, responseText);
          console.log(`[WhatsApp] → ${identifier}: ${responseText.slice(0, 80)}`);
        } else if (responseText) {
          console.log(`[WhatsApp] Response (not sent — not ready): ${responseText.slice(0, 80)}`);
        }
        return;
      } catch (err) {
        lastError = err;
        const status = err.response?.status || 0;
        if (status >= 400 && status < 500) break;
        if (attempt < 3) {
          const delay = 2000 * attempt;
          console.log(`[WhatsApp] Retry ${attempt}/3 in ${delay}ms...`);
          await new Promise(r => setTimeout(r, delay));
        }
      }
    }
    console.error(`[WhatsApp] Agent call failed after retries:`, lastError?.message);
    pendingQueue.unshift({ phone: identifier, message, msgRef });
}

async function processPendingQueue() {
    while (pendingQueue.length > 0) {
        const item = pendingQueue.shift();
        await forwardToAgent(item.phone, item.message, item.msgRef, item.contactName, "whatsapp");
    }
}

// ---- HTTP Endpoints ----

app.post("/send", async (req, res) => {
    const { recipient, message } = req.body;
    let phone = recipient.trim();
    if (!phone.startsWith("+")) {
        phone = phone.startsWith("57") ? `+${phone}` : `+57${phone}`;
    }

    console.log(`[WhatsApp] SEND request → ${phone}: ${message.slice(0, 60)}...`);

    if (!FAKED_MODE && ready && client) {
        try {
            const cleanPhone = phone.replace(/^\+/, "");
            const normPhone = normalizePhone(cleanPhone);
            const chatId = `${cleanPhone}@c.us`;
            const sentMsg = await client.sendMessage(chatId, message);

            // ---------------------------------------------------------------
            // DIAGNOSTIC: inspect all available identifiers on the sent
            // message to find the real phone/ID mapping.
            // ---------------------------------------------------------------
            console.log(`[WhatsApp] SENT_MSG.id=${JSON.stringify(sentMsg?.id)}`);
            console.log(`[WhatsApp] SENT_MSG.to=${sentMsg?.to}`);
            console.log(`[WhatsApp] SENT_MSG.from=${sentMsg?.from}`);
            console.log(`[WhatsApp] SENT_MSG._data.id=${JSON.stringify(sentMsg?._data?.id)}`);
            console.log(`[WhatsApp] SENT_MSG._data.to=${JSON.stringify(sentMsg?._data?.to)}`);
            console.log(`[WhatsApp] SENT_MSG._data.from=${JSON.stringify(sentMsg?._data?.from)}`);

            // Capture the actual chat ID from the sent message response.
            const actualTo = sentMsg?.to || sentMsg?.id?.remote;
            if (actualTo) {
                const actualClean = String(actualTo).replace(/@.*$/, "");
                console.log(`[WhatsApp] actualTo cleaned: ${actualClean} (sent as: ${cleanPhone})`);
                if (actualClean !== cleanPhone && actualClean !== normPhone) {
                    console.log(`[WhatsApp] Mapping internal ID: ${actualClean} → ${normPhone}`);
                    internalIdToPhone.set(actualClean, normPhone);
                }
            }
            // Also check _data.to for nested object format
            const dataTo = sentMsg?._data?.to;
            if (dataTo) {
                const dataToStr = typeof dataTo === 'object' ? (dataTo._serialized || dataTo.server || dataTo.user || JSON.stringify(dataTo)) : String(dataTo);
                const dataToClean = String(dataToStr).replace(/@.*$/, "");
                console.log(`[WhatsApp] _data.to cleaned: ${dataToClean}`);
                if (dataToClean && dataToClean !== cleanPhone && dataToClean !== normPhone && /^\d+$/.test(dataToClean)) {
                    console.log(`[WhatsApp] Mapping _data.to internal ID: ${dataToClean} → ${normPhone}`);
                    internalIdToPhone.set(dataToClean, normPhone);
                }
            }

            console.log(`[WhatsApp] ✅ Sent to ${phone}`);
            return res.json({ status: "sent", detail: `Message sent to ${phone}` });
        } catch (e) {
            console.error(`[WhatsApp] ❌ Send failed:`, e.message || e, `| stack:`, (e.stack || "").slice(0, 200));
            console.log(`[WhatsApp] 📝 Falling back to faked mode`);
            return res.json({
                status: "faked",
                detail: `[FAKED fallback after send error] To ${phone}: ${message.slice(0, 80)}...`,
            });
        }
    }

    console.log(`[WhatsApp] 📝 Faked mode — not actually sent`);
    return res.json({
        status: "faked",
        detail: `[FAKED] Message to ${phone}: ${message.slice(0, 80)}...`,
    });
});

app.post("/simulate-inbound", (req, res) => {
    const { phone, message } = req.body;
    const mid = `${phone}-${message.slice(0, 30)}-${Date.now()}`;
    if (processedMessages.has(mid)) {
        return res.json({ status: "duplicate" });
    }
    processedMessages.add(mid);
    pendingQueue.push({ phone, message });
    res.json({ status: "queued" });
    processPendingQueue();
});

app.get("/health", (req, res) => {
    res.json({
        status: "ok",
        faked_mode: FAKED_MODE,
        agent_url: AGENT_URL,
        whatsapp_ready: ready,
        pending_queue: pendingQueue.length,
    });
});

app.get("/qr-code", (req, res) => {
    if (fs.existsSync(qrImagePath)) {
        return res.sendFile(qrImagePath);
    }
    res.json({ error: "No QR image yet", hint: "Wait for the QR code to appear" });
});

app.listen(PORT, "0.0.0.0", () => {
    console.log(`[WhatsApp] Service running on :${PORT}`);
    console.log(`[WhatsApp] Agent URL: ${AGENT_URL}`);
    console.log(`[WhatsApp] Faked mode: ${FAKED_MODE}`);
});
