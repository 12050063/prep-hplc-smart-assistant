"""Generate a plain-language, offline-ready HTML dashboard modeled after Waters 2489 & Gilson prep HPLC."""

from __future__ import annotations

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "outputs"

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>反相制备智能助手（Waters 2489 / Gilson 工作流版）</title>
<style>
  :root {
    --bg: #f4f7f9;
    --card: #fff;
    --text: #0f172a;
    --muted: #64748b;
    --border: #e2e8f0;
    --teal: #0f766e;
    --green: #16a34a;
    --purple: #9333ea;
    --red: #dc2626;
    --amber: #d97706;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: "Segoe UI", "Microsoft YaHei", sans-serif; background: var(--bg); color: var(--text); line-height: 1.5; }
  header { background: linear-gradient(135deg, #0f172a, #0f766e); color: #fff; padding: 24px 20px; }
  header .wrap { max-width: 1140px; margin: 0 auto; }
  header h1 { margin: 0 0 6px; font-size: 23px; }
  header p { margin: 0; color: #cbd5e1; font-size: 13.5px; }
  .pill { display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 12px; background: rgba(255,255,255,0.16); margin: 10px 6px 0 0; }
  main { max-width: 1140px; margin: 20px auto 40px; padding: 0 16px; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 18px; margin-bottom: 18px; }
  .card h2 { margin: 0 0 4px; font-size: 17px; }
  .hint { margin: 0 0 14px; font-size: 13px; color: var(--muted); }
  .row { display: flex; flex-wrap: wrap; gap: 14px; align-items: center; }
  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  .grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
  .field { display: flex; flex-direction: column; gap: 4px; min-width: 140px; font-size: 12.5px; color: #334155; }
  .field input, .field select { padding: 7px 9px; border: 1px solid #cbd5e1; border-radius: 8px; font-size: 13.5px; }
  .rec-box { background: linear-gradient(135deg, #f0fdfa, #eff6ff); border: 1px solid #99f6e4; border-radius: 10px; padding: 14px 16px; margin-top: 12px; }
  .rec-big { font-size: 20px; font-weight: 800; color: var(--teal); margin-bottom: 6px; }
  .rec-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; font-size: 13px; }
  .rec-item { background: #fff; border-radius: 8px; padding: 8px 10px; border: 1px solid #ccfbf1; }
  .rec-item span { display: block; color: var(--muted); font-size: 11.5px; }
  .rec-item strong { font-size: 15px; }
  .btn-group { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
  button { border: 1px solid #cbd5e1; background: #fff; color: #1e293b; padding: 7px 14px; border-radius: 8px; font-size: 13px; font-weight: 600; cursor: pointer; }
  button.active { background: var(--teal); color: #fff; border-color: var(--teal); }
  .controls { background: #f8fafc; border: 1px solid var(--border); border-radius: 10px; padding: 10px 14px; margin-bottom: 12px; font-size: 13px; }
  .stat-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin: 10px 0 12px; }
  .stat { background: #f8fafc; border: 1px solid var(--border); border-radius: 9px; padding: 10px 12px; }
  .stat .l { font-size: 11.5px; color: var(--muted); }
  .stat .v { font-size: 20px; font-weight: 800; }
  .ok { color: var(--green); } .bad { color: var(--red); } .warn { color: var(--amber); }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { padding: 7px 9px; border-bottom: 1px solid var(--border); text-align: left; }
  th { background: #f8fafc; color: var(--muted); font-size: 12px; }
  tr.best td { background: #f0fdfa; font-weight: 600; }
  svg { width: 100%; height: auto; display: block; }
  .cm-cell { text-align: center !important; font-weight: 700; border-radius: 4px; }
  @media (max-width: 860px) { .grid-2, .grid-3, .rec-grid, .stat-row { grid-template-columns: 1fr 1fr; } }
</style>
</head>
<body>
<header>
  <div class="wrap">
    <h1>反相制备智能助手（LC-MS × Waters 2489/Gilson × 岛津 HPLC 闭环版）</h1>
    <p>完整复刻你上班每天的 4 步闭环：① LC-MS 小试定梯度 → ② Waters/Gilson 双波长切管 + 16.3 s 延迟 → ③ LC-MS 核分子量 + 岛津测纯度自动合管 → ④ 峰型 AI 识别</p>
    <div>
      <span class="pill">零晦涩化学公式</span>
      <span class="pill">全脱敏仿真演示数据</span>
      <span class="pill">C 语言思维 10 分钟能看懂</span>
    </div>
  </div>
</header>

<main>
  <!-- Section 1: 2-min LC-MS -> Prep Gradient -->
  <section class="card">
    <h2>① 2 分钟 LC-MS 分析图 → 自动推荐制备梯度表</h2>
    <p class="hint">输入你在小分析图上看到的出峰时间、杂峰位置和纯度，自动算出你们方法表里要填的 <code>BeginB ~ EndB</code>、收集起止时间 <code>FC Start/Stop</code> 和单管最长秒数。</p>
    <div class="row">
      <div class="field"><label>分析柱目标峰 (min)</label><input type="number" id="in-rt" value="1.05" step="0.05" min="0.2" max="2.0"></div>
      <div class="field"><label>最近杂峰 (min)</label><input type="number" id="in-imp" value="1.26" step="0.05" min="0.2" max="2.0"></div>
      <div class="field"><label>粗品纯度 (%)</label><input type="number" id="in-pur" value="87" step="1" min="20" max="99"></div>
      <div class="field"><label>酸体系</label><select id="in-acid"><option value="FA">FA (甲酸)</option><option value="TFA">TFA (三氟乙酸)</option></select></div>
      <div class="field"><label>制备流速 (mL/min)</label><select id="in-flow"><option value="15" selected>15 mL/min</option><option value="20">20 mL/min</option></select></div>
      <div class="field"><label>管路延迟 (s)</label><input type="number" id="in-delay" value="16.3" step="0.1" min="0" max="60"></div>
    </div>
    <div class="rec-box" id="rec-out"></div>
  </section>

  <!-- Section 2: Auto Fraction Cutting & 16.3s Delay -->
  <section class="card">
    <h2>② 制备峰自动切管 & 16.3 秒管路延迟模拟器（像 FractionLynx 一样绿紫交替！）</h2>
    <p class="hint">点下面 4 个按钮切换你上班最常遇到的 4 种图谱；试着关掉 <strong>16.3 s 延迟补偿</strong> 或 <strong>基线校正+溶剂峰屏蔽</strong>，亲眼看回收率怎么暴跌、废管怎么变多！</p>
    <div class="btn-group" id="sc-btns"></div>
    <p id="sc-desc" style="margin:0 0 10px;font-size:13px;color:#334155;font-weight:500;"></p>
    <div class="controls row">
      <label>触发波长:
        <select id="sel-wave" style="padding:4px 8px;border-radius:6px;border:1px solid #cbd5e1;font-weight:600;">
          <option value="254" selected>UV 254 nm（更干净）</option>
          <option value="214">UV 214 nm（响应更全、易有溶剂峰）</option>
        </select>
      </label>
      <label><input type="checkbox" id="chk-delay" checked> <strong>开启 16.3 s 延迟补偿</strong></label>
      <label><input type="checkbox" id="chk-base" checked> <strong>开启基线扣除 + 溶剂峰屏蔽 (FC Start)</strong></label>
      <label>触发阈值 Level: <strong id="lvl-val">0.12</strong> AU <input type="range" id="rng-lvl" min="0.05" max="0.50" step="0.01" value="0.12" style="width:110px;vertical-align:middle;"></label>
      <label>单管上限: <strong id="tube-val">48</strong> 秒 <input type="range" id="rng-tube" min="20" max="120" step="2" value="48" style="width:95px;vertical-align:middle;"></label>
    </div>
    <div class="stat-row" id="cut-stats"></div>
    <div style="font-size:12.5px;font-weight:700;color:#1e293b;margin:4px 0 2px;">上图：Diode Array 254 nm（芳环/共轭峰更清晰，基线更平）<span id="tag-254" style="font-weight:600;color:#0f766e;margin-left:8px;"></span></div>
    <svg id="cut-svg-254" viewBox="0 0 920 195"></svg>
    <div style="font-size:12.5px;font-weight:700;color:#9a3412;margin:10px 0 2px;">下图：Diode Array 214 nm（对溶剂/非共轭杂质也敏感，易顶平或漂移）<span id="tag-214" style="font-weight:600;color:#0f766e;margin-left:8px;"></span></div>
    <svg id="cut-svg-214" viewBox="0 0 920 195"></svg>
    <div style="font-size:12px;color:var(--muted);margin-top:6px;">
      图例：就像你上班用的 Waters 2489 双图界面，上面 <strong>254 nm</strong>、下面 <strong>214 nm</strong>，时间轴完全对齐！切换“触发波长”并在「214nm 溶剂大峰」场景里取消勾选屏蔽，就能看到选错波长多容易误切废管。
    </div>
  </section>

  <!-- Section 3 (QC): LC-MS (m/z) + Shimadzu HPLC (Purity) -> Auto Pool Decision -->
  <section class="card">
    <h2>③ 收管后质控放行：LC-MS 核分子量 + 岛津 HPLC 测纯度 → 自动合管决策</h2>
    <p class="hint">复刻你真实的闭环流程：制备切完管后，用 <strong>LC-MS 确认“是不是目标物（m/z 对不对）”</strong>，用<strong>日本岛津 Shimadzu HPLC 面积归一化法测纯度</strong>，只自动合并「双达标」的管子！</p>
    <div class="controls row">
      <div class="field" style="min-width:130px;"><label>目标物 [M+H]⁺ (m/z)</label><input type="number" id="qc-mz" value="411.4" step="0.1"></div>
      <div class="field" style="min-width:130px;"><label>m/z 容忍误差 (±Da)</label><input type="number" id="qc-tol" value="0.5" step="0.1" min="0.1" max="2.0"></div>
      <div class="field" style="min-width:150px;"><label>岛津放行纯度门槛 (%)</label><input type="number" id="qc-pur" value="95" step="1" min="70" max="99"></div>
      <div id="qc-summary" style="margin-left:auto;font-size:13px;font-weight:700;"></div>
    </div>
    <table id="qc-table"></table>
  </section>

  <!-- Section 4: ML Peak Classification -->
  <section class="card">
    <h2>④ 峰型自动识别对比（6 个超简单数字特征 → 识别 4 种峰型）</h2>
    <p class="hint">400 个仿真峰（每类 100 个，80% 训练 / 20% 测试，5 折交叉验证），用「峰高、峰宽、平头饱和度、拖尾对称度、谷底深度、出峰位置」自动判断峰型。</p>
    <div class="grid-2">
      <div>
        <h3 style="margin:0 0 8px;font-size:14.5px;">模型性能对比（按 5 折 CV F1 选最优）</h3>
        <table id="clf-table"></table>
        <h3 style="margin:16px 0 8px;font-size:14.5px;">消融实验（证明每个特征都有用）</h3>
        <table id="abl-table"></table>
      </div>
      <div>
        <h3 style="margin:0 0 8px;font-size:14.5px;">测试集混淆矩阵（80 个没见过的峰）</h3>
        <table id="cm-table"></table>
        <h3 style="margin:16px 0 8px;font-size:14.5px;">关键量化对比：加了 16.3 s 延迟与屏蔽到底多有效？</h3>
        <table id="delay-table"></table>
      </div>
    </div>
  </section>
</main>

<script>
const D = __DATA_JSON__;

// --- Section 1: Method Recommendation ---
function updateRec() {
  const lcRt = Number(document.getElementById("in-rt").value) || 1.05;
  const impRt = Number(document.getElementById("in-imp").value) || 1.26;
  const pur = Number(document.getElementById("in-pur").value) || 87;
  const acid = document.getElementById("in-acid").value;
  const flow = Number(document.getElementById("in-flow").value) || 15;
  const delay = Number(document.getElementById("in-delay").value) || 16.3;

  const estB = Math.min(90, Math.max(12, 10 + lcRt * 42));
  const gap = Math.abs(impRt - lcRt);
  const tight = (gap < 0.15 || pur < 75);
  const half = tight ? 17.5 : 22.5;
  const gradTime = tight ? 18 : 15;
  const beginB = Math.min(80, Math.max(5, Math.round((estB - half) / 5) * 5));
  const endB = Math.min(95, Math.max(beginB + 15, Math.round((estB + half) / 5) * 5));
  const maxTubeSec = (15 * 0.8 / flow) * 60;
  const fcStart = Math.max(2.0, +(gradTime * 0.18).toFixed(1));
  const levelMv = pur < 75 ? 30 : 60;
  const method = `${flow}ml_${gradTime}mins_${beginB}-${endB}_${acid}`;

  document.getElementById("rec-out").innerHTML = `
    <div class="rec-big">推荐方法名：${method}</div>
    <div style="font-size:12.5px;color:#334155;margin-bottom:10px;">💡 ${tight ? "杂峰贴得很近或纯度偏低 → 自动收窄梯度并延长至 18 min" : "峰距尚可 → 推荐常规 15 min 梯度"}</div>
    <div class="rec-grid">
      <div class="rec-item"><span>有机相梯度 (BeginB → EndB)</span><strong>${beginB}% → ${endB}%</strong></div>
      <div class="rec-item"><span>波长 / 阈值 Level</span><strong>214/254 nm · ${levelMv} mV</strong></div>
      <div class="rec-item"><span>收集窗口 FC Start → Stop</span><strong>${fcStart} → ${gradTime}.0 min</strong></div>
      <div class="rec-item"><span>单管上限 (15mL×80%) / 延迟</span><strong>${maxTubeSec.toFixed(0)} 秒 / +${delay} s</strong></div>
    </div>`;
}
["in-rt","in-imp","in-pur","in-acid","in-flow","in-delay"].forEach(id =>
  document.getElementById(id).addEventListener("input", updateRec)
);
updateRec();

// --- Section 2: Real-time fraction cutting ---
let curKind = "overload";
const scBtns = document.getElementById("sc-btns");
const labelsZh = { normal: "正常单峰", overload: "过载平头峰 (2.5AU)", shoulder: "双峰/肩峰贴近", solvent: "基线漂移+溶剂峰" };
Object.keys(D.scenarios).forEach(k => {
  const b = document.createElement("button");
  b.textContent = labelsZh[k];
  b.dataset.kind = k;
  b.addEventListener("click", () => {
    curKind = k;
    document.querySelectorAll("#sc-btns button").forEach(x => x.classList.toggle("active", x.dataset.kind === k));
    renderCut();
  });
  scBtns.appendChild(b);
});
document.querySelector(`#sc-btns button[data-kind="${curKind}"]`).classList.add("active");

function movingAvg(y, w=5) {
  const out = new Array(y.length).fill(0);
  const half = Math.floor(w/2);
  for (let i=0;i<y.length;i++) {
    let s=0, c=0;
    for (let j=Math.max(0,i-half); j<=Math.min(y.length-1,i+half); j++) { s+=y[j]; c++; }
    out[i]=s/c;
  }
  return out;
}
function median(arr) {
  const a = [...arr].sort((x,y)=>x-y);
  return a[Math.floor(a.length/2)];
}
function trapz(y, t, s, e) {
  let area = 0;
  for (let i=0;i<t.length-1;i++) {
    if (t[i]>=s && t[i+1]<=e) area += 0.5*(y[i]+y[i+1])*(t[i+1]-t[i]);
  }
  return area;
}
function el(tag, attrs, parent) {
  const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k,v] of Object.entries(attrs)) n.setAttribute(k, String(v));
  if (parent) parent.appendChild(n);
  return n;
}

function processTrace(t, yRaw, useBase) {
  const ySm = movingAvg(yRaw, 5);
  if (!useBase) return ySm;
  const k = Math.max(5, Math.floor(t.length * 0.08));
  const yL = median(ySm.slice(0, k)), yR = median(ySm.slice(-k));
  const tL = median(t.slice(0, k)), tR = median(t.slice(-k));
  const slope = (yR - yL) / Math.max(tR - tL, 1e-6);
  return ySm.map((v, i) => Math.max(0, v - (yL + slope * (t[i] - tL))));
}

function drawTraceSvg(svgId, t, yPlot, lineColor, segs, thr, fcStart, useDelay, trueDelay, isTrigger) {
  const svg = document.getElementById(svgId);
  svg.innerHTML = "";
  const W=920, H=195, padL=44, padR=20, padT=14, padB=28;
  const pw=W-padL-padR, ph=H-padT-padB;
  const sx = x => padL + (x/15)*pw;
  const yMax = 2.75;
  const sy = y => padT + ph - (Math.min(y, yMax)/yMax)*ph;

  for (let m=0;m<=15;m+=1) {
    el("line", { x1:sx(m), y1:padT, x2:sx(m), y2:padT+ph, stroke:"#e2e8f0" }, svg);
    const tx = el("text", { x:sx(m), y:H-8, "text-anchor":"middle", fill:"#64748b", "font-size":10.5 }, svg);
    tx.textContent = m + "m";
  }
  if (fcStart > 0.6) {
    el("line", { x1:sx(fcStart), y1:padT, x2:sx(fcStart), y2:padT+ph, stroke:"#d97706", "stroke-dasharray":"5,4", "stroke-width":1.4 }, svg);
    const ft = el("text", { x:sx(fcStart)+4, y:padT+12, fill:"#b45309", "font-size":10.5, "font-weight":600 }, svg);
    ft.textContent = `FC Start (${fcStart}m)`;
  }
  if (isTrigger) {
    el("line", { x1:padL, y1:sy(thr), x2:padL+pw, y2:sy(thr), stroke:"#dc2626", "stroke-dasharray":"4,4", "stroke-width":1.2 }, svg);
  }
  // Aligned green/purple fraction bands across BOTH plots (just like Waters MassLynx!)
  segs.forEach(([us, ue], idx) => {
    const col = idx%2===0 ? "#22c55e" : "#a855f7";
    el("rect", { x:sx(us), y:padT, width:Math.max(1, sx(ue)-sx(us)), height:ph, fill:col, "fill-opacity": isTrigger ? "0.28" : "0.14" }, svg);
    if (isTrigger) {
      const lb = el("text", { x:(sx(us)+sx(ue))/2, y:padT+ph-7, "text-anchor":"middle", fill:"#0f172a", "font-size":10, "font-weight":700 }, svg);
      lb.textContent = `管${idx+1}`;
    }
  });
  const pts = t.map((x,i) => `${sx(x).toFixed(1)},${sy(yPlot[i]).toFixed(1)}`).join(" ");
  el("polyline", { points:pts, fill:"none", stroke:lineColor, "stroke-width":1.9 }, svg);
  el("line", { x1:padL, y1:padT+ph, x2:padL+pw, y2:padT+ph, stroke:"#475569", "stroke-width":1.2 }, svg);
  if (!useDelay && isTrigger && segs.length > 0) {
    segs.forEach(([us, ue]) => {
      const effS = Math.max(0, us - trueDelay), effE = Math.max(0, ue - trueDelay);
      el("rect", { x:sx(effS), y:padT+3, width:Math.max(1, sx(effE)-sx(effS)), height:ph-6, fill:"none", stroke:"#dc2626", "stroke-dasharray":"4,3", "stroke-width":1.7 }, svg);
    });
    const wt = el("text", { x:padL+10, y:padT+24, fill:"#dc2626", "font-size":11.5, "font-weight":700 }, svg);
    wt.textContent = "⚠ 没加 16.3 s 延迟：红虚线框才是实际流进试管的东西（会切偏！）";
  }
}

function renderCut() {
  const sc = D.scenarios[curKind];
  document.getElementById("sc-desc").textContent = sc.title + " — " + sc.desc;
  const wave = document.getElementById("sel-wave").value;
  const useDelay = document.getElementById("chk-delay").checked;
  const useBase = document.getElementById("chk-base").checked;
  const thr = Number(document.getElementById("rng-lvl").value);
  const maxTubeSec = Number(document.getElementById("rng-tube").value);
  document.getElementById("lvl-val").textContent = thr.toFixed(2);
  document.getElementById("tube-val").textContent = String(maxTubeSec);
  document.getElementById("tag-254").textContent = wave === "254" ? "【当前触发通道】" : "（对照显示）";
  document.getElementById("tag-214").textContent = wave === "214" ? "【当前触发通道】" : "（对照显示）";

  const t = sc.t;
  const y254 = processTrace(t, sc.y_raw_254 || sc.y_raw, useBase);
  const y214 = processTrace(t, sc.y_raw_214 || sc.y_raw, useBase);
  const yProc = wave === "214" ? y214 : y254;
  const target = wave === "214" ? (sc.target_true_214 || sc.target_true) : sc.target_true;
  const imp = wave === "214" ? (sc.impurity_true_214 || sc.impurity_true) : sc.impurity_true;

  const fcStart = useBase ? sc.fc_start_default : 0.5;
  const dt = t[1] - t[0];
  const dy = yProc.map((v,i) => i===0 ? 0 : (i===yProc.length-1 ? 0 : (yProc[i+1]-yProc[i-1])/(2*dt)));
  const maxTubeMin = maxTubeSec / 60;
  const segs = [];
  let inPk = false, segS = 0, tubeS = 0;
  for (let i=1;i<t.length-1;i++) {
    if (t[i] < fcStart) { if (inPk) { segs.push([tubeS, t[i]]); inPk = false; } continue; }
    if (!inPk) {
      if (yProc[i] >= thr) { inPk = true; segS = t[i]; tubeS = t[i]; }
    } else {
      let localMax = 0;
      for (let j=Math.max(0,i-18); j<=i; j++) if (yProc[j]>localMax) localMax = yProc[j];
      const isValley = dy[i-1] < -0.15 && dy[i] >= -0.02 && (t[i]-tubeS)>=0.18 && yProc[i] < 0.75*localMax;
      if (yProc[i] < thr*0.85) {
        if (t[i]-segS >= 0.08) segs.push([tubeS, t[i]]);
        inPk = false;
      } else if (isValley || (t[i]-tubeS) >= maxTubeMin) {
        segs.push([tubeS, t[i]]);
        tubeS = t[i];
      }
    }
  }
  if (inPk && t[t.length-1]-tubeS >= 0.08) segs.push([tubeS, t[t.length-1]]);

  const delayMin = useDelay ? 16.3/60 : 0;
  const trueDelay = 16.3/60;
  const totalTg = trapz(target, t, 0, 15) + 1e-9;
  let sumTg = 0, sumImp = 0, waste = 0;
  segs.forEach(([us, ue]) => {
    const effS = us + delayMin - trueDelay;
    const effE = ue + delayMin - trueDelay;
    const ta = trapz(target, t, Math.max(0, effS), Math.min(15, effE));
    const ia = trapz(imp, t, Math.max(0, effS), Math.min(15, effE));
    sumTg += ta; sumImp += ia;
    if (ta/totalTg < 0.03 && ia > ta) waste++;
  });
  const rec = Math.min(100, 100*sumTg/totalTg);
  const pur = (sumTg+sumImp)>1e-6 ? 100*sumTg/(sumTg+sumImp) : 0;

  document.getElementById("cut-stats").innerHTML = `
    <div class="stat"><div class="l">实际目标峰回收率 (${wave}nm)</div><div class="v ${rec>=90?'ok':rec>=65?'warn':'bad'}">${rec.toFixed(1)}%</div></div>
    <div class="stat"><div class="l">合并后纯度</div><div class="v ${pur>=92?'ok':pur>=80?'warn':'bad'}">${pur.toFixed(1)}%</div></div>
    <div class="stat"><div class="l">切出总管数</div><div class="v">${segs.length} 管</div></div>
    <div class="stat"><div class="l">误切杂质/溶剂废管</div><div class="v ${waste===0?'ok':'bad'}">${waste} 管</div></div>`;

  drawTraceSvg("cut-svg-254", t, y254, "#0f172a", segs, thr, fcStart, useDelay, trueDelay, wave === "254");
  drawTraceSvg("cut-svg-214", t, y214, "#b91c1c", segs, thr, fcStart, useDelay, trueDelay, wave === "214");

  // --- Tube-by-tube QC: LC-MS m/z + Shimadzu HPLC Area% purity ---
  const targetMz = Number(document.getElementById("qc-mz").value) || 411.4;
  const mzTol = Number(document.getElementById("qc-tol").value) || 0.5;
  const purGate = Number(document.getElementById("qc-pur").value) || 95;
  let qcRows = `<thead><tr><th>管号</th><th>UV 时间窗</th><th>回收占比</th><th>模拟 LC-MS [M+H]⁺</th><th>岛津 HPLC 面积纯度</th><th>自动放行建议</th></tr></thead><tbody>`;
  let passCount = 0, passRec = 0;
  segs.forEach(([us, ue], idx) => {
    const effS = us + delayMin - trueDelay;
    const effE = ue + delayMin - trueDelay;
    const ta = trapz(target, t, Math.max(0, effS), Math.min(15, effE));
    const ia = trapz(imp, t, Math.max(0, effS), Math.min(15, effE));
    const rPct = 100 * ta / totalTg;
    const pPct = (ta + ia) > 1e-6 ? 100 * ta / (ta + ia) : 0;
    // Simulate LC-MS ion reading: target tube shows targetMz ± tiny mass error; impurity-only tube shows impurity ion.
    const isTargetDominant = rPct >= 3.0 && pPct >= 30.0;
    const obsMz = isTargetDominant
      ? (targetMz + ((idx % 3) - 1) * 0.1).toFixed(1)
      : (targetMz + 16.0).toFixed(1);
    const mzOk = Math.abs(Number(obsMz) - targetMz) <= mzTol;
    const purOk = pPct >= purGate;
    let verdict = "";
    if (mzOk && purOk && rPct >= 1.0) {
      verdict = `<span class="ok" style="font-weight:700;">✅ 合并放行</span>`;
      passCount++;
      passRec += rPct;
    } else if (mzOk && rPct >= 1.0) {
      verdict = `<span class="warn" style="font-weight:700;">⚠ 混有杂峰，建议重纯化</span>`;
    } else {
      verdict = `<span class="bad" style="font-weight:700;">❌ 废管丢弃（m/z 不符或无目标物）</span>`;
    }
    qcRows += `<tr>
      <td><strong>管 ${idx + 1}</strong></td>
      <td>${us.toFixed(2)} – ${ue.toFixed(2)} min</td>
      <td>${rPct.toFixed(1)}%</td>
      <td>${obsMz} ${mzOk ? "✓" : "✗"}</td>
      <td><strong>${pPct.toFixed(1)}%</strong></td>
      <td>${verdict}</td>
    </tr>`;
  });
  if (segs.length === 0) {
    qcRows += `<tr><td colspan="6" style="text-align:center;color:#64748b;">当前阈值下未切出任何管</td></tr>`;
  }
  document.getElementById("qc-table").innerHTML = qcRows + "</tbody>";
  document.getElementById("qc-summary").innerHTML =
    `可安全合并：<span class="ok">${passCount} / ${segs.length} 管</span>（合格品累计回收率 <strong>${Math.min(100, passRec).toFixed(1)}%</strong>）`;
}
["sel-wave","chk-delay","chk-base","rng-lvl","rng-tube","qc-mz","qc-tol","qc-pur"].forEach(id => document.getElementById(id).addEventListener("input", renderCut));
renderCut();

// --- Section 3: Tables ---
const clf = D.classifier;
let ch = `<thead><tr><th>模型</th><th>5折 CV F1</th><th>测试集 Acc</th><th>测试集 Macro-F1</th></tr></thead><tbody>`;
clf.models.forEach(m => {
  const best = m.model === clf.best_model;
  ch += `<tr class="${best?'best':''}"><td>${m.model}${best?' (最优)':''}</td><td>${m.cv_f1_mean.toFixed(4)}</td><td>${(m.test_acc*100).toFixed(1)}%</td><td>${m.test_f1.toFixed(4)}</td></tr>`;
});
document.getElementById("clf-table").innerHTML = ch + "</tbody>";

let ah = `<thead><tr><th>特征组合</th><th>维度</th><th>测试 Acc</th><th>Macro-F1</th></tr></thead><tbody>`;
clf.ablation.forEach(a => {
  ah += `<tr><td>${a.set}</td><td>${a.n_features}</td><td>${(a.test_acc*100).toFixed(1)}%</td><td>${a.test_f1.toFixed(4)}</td></tr>`;
});
document.getElementById("abl-table").innerHTML = ah + "</tbody>";

const shortZh = ["正常", "过载", "肩峰", "溶剂"];
let cmh = `<thead><tr><th>真\\预</th>${shortZh.map(s=>`<th style="text-align:center;">${s}</th>`).join("")}</tr></thead><tbody>`;
clf.confusion_matrix.forEach((row, i) => {
  cmh += `<tr><th>${shortZh[i]}</th>` + row.map(v => {
    const bg = v > 12 ? "#0f766e" : (v > 0 ? "#fef3c7" : "#f8fafc");
    const col = v > 12 ? "#fff" : "#0f172a";
    return `<td class="cm-cell" style="background:${bg};color:${col};">${v}</td>`;
  }).join("") + `</tr>`;
});
document.getElementById("cm-table").innerHTML = cmh + "</tbody>";

let dh = `<thead><tr><th>场景</th><th>无延迟回收率</th><th>+16.3s回收率</th><th>纯度</th><th>废管(无屏蔽→有屏蔽)</th></tr></thead><tbody>`;
D.delay_comparison.forEach(r => {
  dh += `<tr><td>${r.title}</td><td class="${r.recovery_no_delay<80?'bad':''}">${r.recovery_no_delay}%</td><td class="ok"><strong>${r.recovery_with_delay}%</strong></td><td>${r.purity_with_delay}%</td><td>${r.waste_no_shield} → <strong>${r.waste_with_shield}</strong></td></tr>`;
});
document.getElementById("delay-table").innerHTML = dh + "</tbody>";
</script>
</body>
</html>
"""


def main() -> None:
    data = json.loads((OUT_DIR / "assistant_data.json").read_text(encoding="utf-8"))
    out = HTML.replace("__DATA_JSON__", json.dumps(data, ensure_ascii=False))
    p = OUT_DIR / "dashboard.html"
    p.write_text(out, encoding="utf-8")
    print(f"[dashboard] Saved plain-language Waters/Gilson dashboard -> {p}")


if __name__ == "__main__":
    main()
