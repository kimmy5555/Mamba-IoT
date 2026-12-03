from flask import Flask, jsonify, request

app = Flask(__name__)
led_on = False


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
    padding: 60px 20px;
    font-family: Arial, sans-serif;
    background: #141821;
    color: white;
    text-align: center;
}
h1 { color: #f5c451; font-size: 42px; }
.card {
    max-width: 500px;
    margin: 30px auto;
    padding: 30px;
    border-radius: 18px;
    background: #252b36;
}
button {
    padding: 14px 30px;
    margin: 10px;
    border: none;
    border-radius: 10px;
    background: #f5c451;
    font-size: 17px;
    font-weight: bold;
    cursor: pointer;
}
button.off { background: #a8b0be; }
#status { font-size: 24px; margin: 24px; }
small { color: #a8b0be; }
</style>
</head>
<body>
<h1>Mamba-IoT</h1>
<h2>智慧聲控與起床輔助系統</h2>

<div class="card">
    <h2>💡 LED 控制</h2>
    <p id="status">讀取中...</p>
    <button onclick="setLED(true)">開燈</button>
    <button class="off" onclick="setLED(false)">關燈</button>
    <p><small>目前為 Mac 模擬模式</small></p>
</div>

<script>
async function refreshStatus() {
    try {
        const response = await fetch("/api/status");
        if (!response.ok) throw new Error("讀取失敗");
        const data = await response.json();
        document.getElementById("status").textContent =
            data.led ? "🟡 LED 已開啟" : "⚫ LED 已關閉";
    } catch (error) {
        document.getElementById("status").textContent = "連線失敗";
    }
}

async function setLED(value) {
    try {
        const response = await fetch("/api/led", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({on: value})
        });
        if (!response.ok) throw new Error("設定失敗");
        await refreshStatus();
    } catch (error) {
        alert("無法更新 LED 狀態");
    }
}

refreshStatus();
</script>
</body>
</html>
"""


@app.route("/api/status")
def status():
    return jsonify({
        "system": "Mamba-IoT",
        "mode": "simulation",
        "led": led_on
    })


@app.route("/api/led", methods=["POST"])
def set_led():
    global led_on

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or type(data.get("on")) is not bool:
        return jsonify({"error": "on must be a boolean"}), 400

    led_on = data["on"]
    print("LED 模擬狀態：", "開啟" if led_on else "關閉")
    return jsonify({"led": led_on})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
