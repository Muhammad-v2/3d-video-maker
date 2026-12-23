import base64
import hashlib
import os
import socket
import ssl
import struct
import time
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone

SCENES = [
    ("scene1.mp3", "В двенадцать лет Илон Маск написал первую игру и продал её за пятьсот долларов."),
    ("scene2.mp3", "Потом он рискнул всем в интернете, продал долю в PayPal и стал миллионером."),
    ("scene3.mp3", "Но в две тысячи восьмом Tesla и SpaceX чуть не обанкротились. Все говорили: это конец!"),
    ("scene4.mp3", "Но вместо того чтобы сдаться, он запустил ракету, которая научилась возвращаться обратно!"),
    ("scene5.mp3", "И сегодня его главная мечта — построить город на Марсе. А о чём мечтаешь ты?"),
]

# Edge TTS Sec-MS-GEC token generator (pure stdlib)
TRUSTED_CLIENT_TOKEN = "6A5AA1D4EAFF4E9FB37E23D68491D6F4"
WIN_EPOCH = 11644473600

def generate_sec_ms_gec():
    ticks = time.time() + WIN_EPOCH
    ticks -= ticks % 300
    ticks *= 10_000_000
    str_to_hash = f"{ticks:.0f}{TRUSTED_CLIENT_TOKEN}"
    return hashlib.sha256(str_to_hash.encode("ascii")).hexdigest().upper()

def ws_send_text(sock, text):
    payload = text.encode("utf-8")
    mask = os.urandom(4)
    header = bytearray([0x81])
    n = len(payload)
    if n < 126:
        header.append(0x80 | n)
    elif n < 65536:
        header.append(0x80 | 126)
        header.extend(struct.pack("!H", n))
    else:
        header.append(0x80 | 127)
        header.extend(struct.pack("!Q", n))
    header.extend(mask)
    masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    sock.sendall(header + masked)

def ws_recv_frame(sock):
    def recvn(k):
        buf = bytearray()
        while len(buf) < k:
            chunk = sock.recv(k - len(buf))
            if not chunk:
                return None
            buf.extend(chunk)
        return bytes(buf)

    hdr = recvn(2)
    if not hdr:
        return None, None
    b1, b2 = hdr[0], hdr[1]
    opcode = b1 & 0x0F
    masked = (b2 & 0x80) != 0
    length = b2 & 0x7F
    if length == 126:
        length = struct.unpack("!H", recvn(2))[0]
    elif length == 127:
        length = struct.unpack("!Q", recvn(8))[0]
    mask = recvn(4) if masked else None
    data = recvn(length) if length else b""
    if data is None:
        return None, None
    if masked and mask:
        data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
    return opcode, data

def edge_tts_save(text, out_path, voice="ru-RU-DmitryNeural", rate="+6%"):
    conn_id = uuid.uuid4().hex
    gec = generate_sec_ms_gec()
    host = "speech.platform.bing.com"
    path = (
        f"/consumer/speech/synthesize/readaloud/edge/v1"
        f"?TrustedClientToken={TRUSTED_CLIENT_TOKEN}"
        f"&Sec-MS-GEC={gec}&Sec-MS-GEC-Version=1-130.0.2849.68"
        f"&ConnectionId={conn_id}"
    )
    key = base64.b64encode(os.urandom(16)).decode("ascii")
    ctx = ssl.create_default_context()
    raw = socket.create_connection((host, 443), timeout=15)
    sock = ctx.wrap_socket(raw, server_hostname=host)
    req = (
        f"GET {path} HTTP/1.1\r\n"
        f"Host: {host}\r\n"
        f"Upgrade: websocket\r\n"
        f"Connection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {key}\r\n"
        f"Sec-WebSocket-Version: 13\r\n"
        f"Origin: chrome-extension://jdiccldimpdaibmpdkjnbmckianbfold\r\n"
        f"User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36 Edg/130.0.0.0\r\n"
        f"\r\n"
    )
    sock.sendall(req.encode("ascii"))
    resp = b""
    while b"\r\n\r\n" not in resp:
        chunk = sock.recv(4096)
        if not chunk:
            break
        resp += chunk
    if b"101" not in resp.split(b"\r\n", 1)[0]:
        sock.close()
        raise RuntimeError(f"WS handshake failed: {resp.split(b'\\r\\n', 1)[0]!r}")

    ts = datetime.now(timezone.utc).strftime("%a %b %d %Y %H:%M:%S GMT+0000 (Coordinated Universal Time)")
    cfg = (
        f"X-Timestamp:{ts}\r\n"
        f"Content-Type:application/json; charset=utf-8\r\n"
        f"Path:speech.config\r\n\r\n"
        f'{{"context":{{"synthesis":{{"audio":{{"metadataoptions":{{"sentenceBoundaryEnabled":"false","wordBoundaryEnabled":"false"}},"outputFormat":"audio-24khz-48kbitrate-mono-mp3"}}}}}}}}'
    )
    ws_send_text(sock, cfg)

    req_id = uuid.uuid4().hex
    ssml = (
        f"<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='ru-RU'>"
        f"<voice name='{voice}'><prosody rate='{rate}' pitch='+0Hz'>{text}</prosody></voice>"
        f"</speak>"
    )
    ssml_msg = (
        f"X-RequestId:{req_id}\r\n"
        f"Content-Type:application/ssml+xml\r\n"
        f"X-Timestamp:{ts}\r\n"
        f"Path:ssml\r\n\r\n"
        f"{ssml}"
    )
    ws_send_text(sock, ssml_msg)

    audio = bytearray()
    while True:
        opcode, data = ws_recv_frame(sock)
        if opcode is None or opcode == 8:
            break
        if opcode == 1:
            txt = data.decode("utf-8", errors="ignore")
            if "Path:turn.end" in txt:
                break
        elif opcode == 2 and len(data) > 2:
            hdr_len = struct.unpack("!H", data[:2])[0]
            audio.extend(data[2 + hdr_len:])
    sock.close()
    if len(audio) < 1000:
        raise RuntimeError(f"Audio too small: {len(audio)} bytes")
    with open(out_path, "wb") as f:
        f.write(audio)
    return len(audio)

def gtts_save(text, out_path):
    q = urllib.parse.quote(text)
    url = f"https://translate.google.com/translate_tts?ie=UTF-8&tl=ru&client=tw-ob&q={q}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = r.read()
    with open(out_path, "wb") as f:
        f.write(data)
    return len(data)

if __name__ == "__main__":
    engine = "Edge Neural TTS (ru-RU-DmitryNeural)"
    for fname, text in SCENES:
        try:
            size = edge_tts_save(text, fname)
            print(f"[OK] {fname} ({size} bytes) via {engine}")
        except Exception as e:
            print(f"[WARN] Edge failed for {fname}: {e}")
            size = gtts_save(text, fname)
            print(f"[OK] {fname} ({size} bytes) via Google TTS fallback")
