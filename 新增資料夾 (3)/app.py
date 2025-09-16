import streamlit as st
import streamlit.components.v1 as components
import requests
import json

st.title("QR Code 防詐騙掃描器（進階版）")

# ==== 後端防詐騙 API 查詢函式 ====
def check_safe_browsing(url: str) -> str:
    api_key = "YOUR_GOOGLE_API_KEY"  # 改成你的 API Key
    endpoint = f"https://safebrowsing.googleapis.com/v4/threatMatches:find?key={api_key}"
    payload = {
        "client": {"clientId": "qr-scanner", "clientVersion": "1.0"},
        "threatInfo": {
            "threatTypes": ["MALWARE","SOCIAL_ENGINEERING","UNWANTED_SOFTWARE"],
            "platformTypes": ["ANY_PLATFORM"],
            "threatEntryTypes": ["URL"],
            "threatEntries": [{"url": url}]
        }
    }
    try:
        resp = requests.post(endpoint, json=payload, timeout=5)
        data = resp.json()
        return "已知詐騙" if "matches" in data else "安全"
    except Exception as e:
        print("API 查詢失敗:", e)
        return "API 錯誤"

# ==== 前端 HTML + JS ====
html_code = """
<div id="qr-container"></div>
<video id="qr-video" width="300" height="200" autoplay muted></video>
<br>
<button id="start-scan">開始掃描</button>
<button id="stop-scan">停止掃描</button>
<button id="export-csv">下載 CSV</button>

<script src="https://unpkg.com/@zxing/library@latest"></script>
<script>
document.addEventListener("DOMContentLoaded", () => {
    const video = document.getElementById("qr-video");
    const container = document.getElementById("qr-container");

    let codeReader = new ZXing.BrowserQRCodeReader();
    let scanning = false;
    let stream = null;
    let history = [];

    const blacklist = ["bit.ly","free","login","bank","password","update","verify"];

    // 前端判定
    async function checkFraud(text) {
        // URL 格式檢查
        try { new URL(text); } catch { return "疑似詐騙"; }
        if (blacklist.some(keyword => text.toLowerCase().includes(keyword))) { return "疑似詐騙"; }

        // 呼叫 Streamlit 後端 Python 查 API
        const response = await fetch("/?url_to_check="+encodeURIComponent(text));
        const result = await response.text();
        return result || "安全";
    }

    document.getElementById("start-scan").addEventListener("click", async () => {
        if (scanning) return;
        scanning = true;
        try {
            stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
            video.srcObject = stream;
            codeReader.decodeFromVideoElement(video, async (result, err) => {
                if (result) {
                    if (!history.some(item => item.qr === result.text)) {
                        const status = await checkFraud(result.text);
                        const time = new Date();
                        const timestamp = time.getFullYear()+"-"+String(time.getMonth()+1).padStart(2,'0')+"-"+String(time.getDate()).padStart(2,'0')+" "+
                                          String(time.getHours()).padStart(2,'0')+":"+String(time.getMinutes()).padStart(2,'0')+":"+String(time.getSeconds()).padStart(2,'0');
                        history.push({qr: result.text, status: status, time: timestamp});
                        renderHistory();
                    }
                }
            });
        } catch (err) {
            console.error("無法存取相機:", err);
            scanning = false;
        }
    });

    document.getElementById("stop-scan").addEventListener("click", () => {
        if (!scanning) return;
        if (stream) { stream.getTracks().forEach(track => track.stop()); video.srcObject = null; }
        scanning = false;
    });

    function renderHistory() {
        container.replaceChildren(...history.map((item,index) => {
            const p = document.createElement("p");
            p.textContent = (index+1)+". QR: "+item.qr+" | 判定: "+item.status+" | 時間: "+item.time;
            return p;
        }));
    }

    document.getElementById("export-csv").addEventListener("click", () => {
        if (history.length === 0) { alert("沒有掃描紀錄可下載！"); return; }
        const now = new Date();
        const timestamp = now.getFullYear() + "-" +
                          String(now.getMonth()+1).padStart(2,'0') + "-" +
                          String(now.getDate()).padStart(2,'0') + "_" +
                          String(now.getHours()).padStart(2,'0') + "-" +
                          String(now.getMinutes()).padStart(2,'0') + "-" +
                          String(now.getSeconds()).padStart(2,'0');
        const filename = "qr_scan_history_" + timestamp + ".csv";
        let csvContent = "data:text/csv;charset=utf-8,序號,掃描結果,判定,掃描時間\\n";
        history.forEach((item,index) => {
            csvContent += (index+1)+","+item.qr+","+item.status+","+item.time+"\\n";
        });
        const encodedUri = encodeURI(csvContent);
        const link = document.createElement("a");
        link.setAttribute("href", encodedUri);
        link.setAttribute("download", filename);
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    });
});
</script>
"""

components.html(html_code, height=600)

# ==== 後端接收前端 URL 查詢 ====
import urllib.parse

query_params = st.experimental_get_query_params()
if "url_to_check" in query_params:
    url = query_params["url_to_check"][0]
    result = check_safe_browsing(url)
    st.write(result)
