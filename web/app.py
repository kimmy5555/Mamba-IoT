import math
import subprocess
import threading
import time
from pathlib import Path

from flask import Flask, jsonify, request

app = Flask(__name__)

led_on = False
timer_deadline = None
timer_lock = threading.Lock()

AUDIO_DIR = Path(__file__).resolve().parent.parent / "audio"


def play_timer_sound():
    sound = AUDIO_DIR / "timer.aiff"
    if sound.exists():
        subprocess.run(["afplay", str(sound)], check=False)
    else:
        print("找不到 timer.aiff")


def timer_worker():
    global timer_deadline

    while True:
        finished = False

        with timer_lock:
            if timer_deadline is not None:
                if time.monotonic() >= timer_deadline:
                    timer_deadline = None
                    finished = True

        if finished:
            print("⏳ 倒數結束！")
            threading.Thread(
                target=play_timer_sound,
                daemon=True
            ).start()

        time.sleep(0.1)


@app.route("/")
def home():
    return """
<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mamba-IoT 控制中心</title>
<style>
body {
    margin: 0;
    padding: 45px 20px;
    font-family: Arial, sans-serif;
    background: #141821;
    color: white;
    text-align: center;
}
h1 {
    color: #f5c451;
    font-size: 42px;
}
.card {
    max-width: 520px;
    margin: 25px auto;
    padding: 30px;
    border-radius: 18px;
    background: #252b36;
}
button {
    padding: 13px 25px;
    margin: 8px;
    border: none;
    border-radius: 10px;
    background: #f5c451;
    font-size: 16px;
    font-weight: bold;
    cursor: pointer;
}
button.off {
    background: #a8b0be;
}
input {
    width: 115px;
    padding: 12px;
    border-radius: 9px;
    border: none;
    font-size: 17px;
    text-align: center;
}
#ledStatus {
    font-size: 24px;
}
#timerDisplay {
    font-size: 48px;
    color: #f5c451;
    font-weight: bold;
    margin: 22px;
}
small { color: #a8b0be; }
</style>
</head>
<body>

<h1>Mamba-IoT</h1>
<h2>智慧聲控與起床輔助系統</h2>

<div class="card">
    <h2>💡 LED 控制</h2>
    <p id="ledStatus">讀取中...</p>
    <button onclick="setLED(true)">開燈</button>
    <button class="off" onclick="setLED(false)">關燈</button>
    <p><small>目前為 Mac 模擬模式</small></p>
</div>

<div class="card">
    <h2>⏳ 倒數計時器</h2>
    <p>設定倒數秒數</p>
    <input id="seconds" type="number"
           min="1" max="86400" value="10">
    <div id="timerDisplay">00:00</div>
    <button onclick="startTimer()">開始倒數</button>
    <button class="off" onclick="cancelTimer()">取消倒數</button>
    <p id="timerMessage">尚未開始</p>
</div>

<script>
let previousActive = false;

async function refreshStatus() {
    try {
        const response = await fetch("/api/status");
        if (!response.ok) throw new Error("讀取失敗");

        const data = await response.json();

        document.getElementById("ledStatus").textContent =
            data.led ? "🟡 LED 已開啟" : "⚫ LED 已關閉";

        const remaining = data.timer_remaining;
        const minutes = Math.floor(remaining / 60);
        const seconds = remaining % 60;

        document.getElementById("timerDisplay").textContent =
            String(minutes).padStart(2, "0") + ":" +
            String(seconds).padStart(2, "0");

        if (data.timer_active) {
            document.getElementById("timerMessage").textContent =
                "倒數進行中...";
        } else if (previousActive) {
            document.getElementById("timerMessage").textContent =
                "⏰ 倒數已結束！";
        }

        previousActive = data.timer_active;

    } catch (error) {
        document.getElementById("timerMessage").textContent =
            "無法連接伺服器";
    }
}

async function sendJSON(url, body) {
    const response = await fetch(url, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(body)
    });

    if (!response.ok) {
        throw new Error("操作失敗");
    }

    return response.json();
}

async function setLED(on) {
    try {
        await sendJSON("/api/led", {on});
        await refreshStatus();
    } catch (error) {
        alert("LED 設定失敗");
    }
}

async function startTimer() {
    const seconds = Number(
        document.getElementById("seconds").value
    );

    if (!Number.isInteger(seconds) ||
        seconds < 1 || seconds > 86400) {
        alert("請輸入 1～86400 秒的整數");
        return;
    }

    try {
        await sendJSON("/api/timer/start", {seconds});
        previousActive = true;
        await refreshStatus();
    } catch (error) {
        alert("倒數啟動失敗");
    }
}

async function cancelTimer() {
    try {
        await sendJSON("/api/timer/cancel", {});
        previousActive = false;
        document.getElementById("timerMessage").textContent =
            "已取消倒數";
        await refreshStatus();
    } catch (error) {
        alert("取消倒數失敗");
    }
}

refreshStatus();
setInterval(refreshStatus, 500);
</script>
</body>
</html>
"""


@app.route("/api/status")
def status():
    with timer_lock:
        deadline = timer_deadline

    remaining = (
        max(0, math.ceil(deadline - time.monotonic()))
        if deadline is not None else 0
    )

    return jsonify({
        "system": "Mamba-IoT",
        "mode": "simulation",
        "led": led_on,
        "timer_active": deadline is not None,
        "timer_remaining": remaining
    })


@app.route("/api/led", methods=["POST"])
def set_led():
    global led_on

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or type(data.get("on")) is not bool:
        return jsonify({"error": "Invalid LED value"}), 400

    led_on = data["on"]
    print("LED 模擬狀態：", "開啟" if led_on else "關閉")

    return jsonify({"led": led_on})


@app.route("/api/timer/start", methods=["POST"])
def start_timer():
    global timer_deadline

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid input"}), 400

    seconds = data.get("seconds")

    if type(seconds) is not int or not 1 <= seconds <= 86400:
        return jsonify({"error": "Invalid seconds"}), 400

    with timer_lock:
        timer_deadline = time.monotonic() + seconds

    print(f"⏳ 開始倒數 {seconds} 秒")
    return jsonify({"success": True})


@app.route("/api/timer/cancel", methods=["POST"])
def cancel_timer():
    global timer_deadline

    with timer_lock:
        timer_deadline = None

    print("❌ 倒數已取消")
    return jsonify({"success": True})


if __name__ == "__main__":
    threading.Thread(
        target=timer_worker,
        daemon=True
    ).start()

    app.run(host="127.0.0.1", port=5000, debug=False)
