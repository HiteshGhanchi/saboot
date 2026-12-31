# Calling Saboot from a phone

The caller dials, Saboot answers, and they talk. No page is needed.

## One call, step by step

| What happens | Record |
|---|---|
| The phone company opens a connection to `/phone/<key>` | caller's number, call id |
| Saboot looks up the number | `+910000000101` → customer `C-101`, Asha. From here only her orders exist for this call |
| Saboot greets and asks which item it is about | no case yet |
| "हेलो, मेरा केटल टूटा हुआ आया है" | item *kettle* → order `SB-10482`, case `K-1` opened, `channel: phone` |
| "kettle का ऑर्डर मिल गया", then it asks for a photo | reason: damaged |
| "मेरे पास फ़ोटो नहीं है" | rule R-10: pickup, and the item is checked there |
| Saboot asks for a clear yes to the pickup | marked as heard only when the phone company reports it was played |
| "हाँ" to the question, or key 1 | consent, then the pickup request |

From the moment the order is known, a phone call runs through the same code as a call on the page: same rules, same records, same traces.

## What is different without a screen

- **Whose orders:** only those of the account the number belongs to. A number on no account gets no order information, and safety warnings still work ([CHECKS.md](CHECKS.md)).
- **Finding the order:** by the item's name, or the last three digits of the order number, spoken or on the keypad. After three failed tries Saboot says it cannot find the order and ends the call.
- **Yes and no buttons** become keys 1 and 2. The first time an answer is not a clear yes or no, Saboot asks again and explains the keys. They work only after that, and only once the question was heard to its end.
- **Photo:** the caller can add it on the order page while on the line. The page shows that they are on the phone. Without a photo the item is checked at pickup.
- **Address and invoice** stay on the order page. Saboot says so.
- **Interrupting:** what was cut off never counts as heard.

## Ways to connect, and what they cost

Checked on 25 December 2026.

| Way | Free part | Who can call | Limits |
|---|---|---|---|
| **Asterisk on your computer** | free, open source, no account | a phone on the same Wi-Fi, with a free calling app | not a normal phone number |
| **Exotel** | trial with an Indian number and ₹1000 credit, 15 days | your own number directly, others after a PIN | connecting a voice agent needs company KYC and approval by email |
| **LiveKit Phone Numbers** | one US number, 50 minutes a month | anyone, but from India it is an international call for the caller | **needs a small connector that is not built** |
| **Twilio** | 75 trial minutes | verified numbers | **the trial blocks `<Stream>`, which this needs.** Works on a paid account |

## A. Free: your phone, your Wi-Fi

You need Docker Desktop and a SIP calling app on the phone, such as Linphone (free, open source).

1. Find your computer's address. It is the IPv4 line under Wi-Fi:

   ```powershell
   ipconfig
   ```
2. In `.env`, set `LAN_IP` to that address and `SIP_PASSWORD` to a long password you make up.
3. Start the exchange:

   ```powershell
   docker compose --env-file .env -f exchange/compose.yml up -d
   ```
4. Start Saboot in the same window. Set the keys as in the README first:

   ```powershell
   $env:SABOOT_EXCHANGE = "9099"
   ```

   ```powershell
   .venv\Scripts\python -m saboot
   ```
5. In the calling app add a SIP account: user name `phone`, your password, domain = your computer's address, transport UDP.
6. Dial **100**.

If the app does not connect, Windows Firewall is the usual reason: allow Docker on private networks. Never open these ports on your router, because strangers scan for open phone exchanges.

To stop it: `docker compose --env-file .env -f exchange/compose.yml down`

## B. A real Indian number: Exotel

1. Create a trial account at exotel.com and verify your phone.
2. Complete KYC, and write to hello@exotel.com to ask for the **Voicebot applet** on your account. Ask if they can enable it during the trial for a hackathon.
3. Put Saboot on a public address: the container from [DEPLOY.md](DEPLOY.md), or a tunnel to your computer.
4. Make a key and give it to the server as `SABOOT_PHONE_KEY`. It needs at least 16 characters:

   ```powershell
   .venv\Scripts\python -c "import secrets; print(secrets.token_urlsafe(24))"
   ```
5. In Exotel, create a call flow with the Voicebot applet and the address `wss://YOUR-ADDRESS/phone/YOUR-KEY`. Connect your number to that flow and call it.

**Twilio (paid account):** set the number's voice webhook to `https://YOUR-ADDRESS/phone/YOUR-KEY`, method POST.

**To try it with your own phone,** tell the server which demo customer your number stands for. Keep this in the server's settings, never in the code:

```powershell
$env:SABOOT_CALLERS = "YOUR-NUMBER=C-101"
```

The calling app from part A signs in with a password, so it stands for `C-101`. `SABOOT_APP_ACCOUNT` changes that.

The key is the only lock on this door. Anyone who has it can use up your listening and model credit, so treat it like a password. `SABOOT_DAILY_TURNS` limits the damage on a public server.

## Test it without a phone

```powershell
$env:SABOOT_PHONE_KEY = "at-least-16-characters"
```

Start Saboot with it, then in a second window with the same setting:

```powershell
.venv\Scripts\python evals/phone_call.py exotel refund
```

A computer voice plays the caller, at phone quality and in real time. `twilio` and `asterisk` play the other formats; `asterisk` also needs `SABOOT_EXCHANGE`.

## Known limits

- **No real phone company has called it yet.** The formats follow their documentation and are tested with our own imitation of them.
- **A caller's number can be faked.** So a call can never change where money goes or where a parcel goes. Someone who fakes a number could still hear about that customer's orders. A one-time code by SMS would close this, and it is not built.
- On a public server each caller gets a private demo shop, so the photo cannot be added from the page there. The pickup path works.
