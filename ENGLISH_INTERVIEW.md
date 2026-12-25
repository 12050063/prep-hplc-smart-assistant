# 广州大学复试：简历文案 + 英文自我介绍 + 3 道英文项目追问

## 一、1 页 A4 纸质简历直接复制版（项目经历板块）

> **面向反相制备液相色谱的智能切管与质控辅助系统**　｜　个人独立实践（AI 协同开发）  
> **技术栈**：C 语言（`fraction_cutter.c`）、Python、NumPy、scikit-learn、Matplotlib、HTML/SVG  
> - **业务建模**：结合本人制药工程反相制备经验（Waters 2489、Gilson、岛津 HPLC、LC-MS），构建“小试定梯度 → 双波长（254/214 nm）自动切管 → 质控合管 → 峰型识别”四步全脱敏闭环系统。  
> - **核心算法**：使用纯 C 语言（结构体 + 指针 + 状态机，`O(n)` 复杂度）实现滑动平均去噪、线性基线扣除、一阶差分谷底检测与 **16.3 s 管路延迟补偿**。  
> - **量化结果**：仿真实验表明，延迟补偿使正常峰回收率从 **84.4% 提升至 97.8%**，基线扣除与 `FC Start` 屏蔽将 214 nm 溶剂峰误切废管从 **4 管降至 0 管**；基于 6 维可解释特征进行 4 类峰型分类，消融实验显示 Macro-F1 由 2 维 **0.7812 提升至 6 维 1.0000**（5 折 CV F1 = **0.9906**），并诚实分析肩峰交叉（纯度 79.0%）与仿真边界局限。

---

## 二、英文自我介绍（约 60 秒，口语顺畅版）

> Good morning / afternoon, professors. My name is **[你的名字]**, and I graduated from **[本科学校]** majoring in **Pharmaceutical Engineering**.
>
> Although I am a cross-major candidate, my practical work in **reversed-phase preparative HPLC** motivated me to switch to Computer Science. During lab purification using Waters 2489, Gilson, Shimadzu HPLC, and LC-MS, I noticed that setting gradients, avoiding solvent peaks, and compensating for tubing delays still heavily relied on manual experience.
>
> To address this, I built a lightweight **intelligent fraction-cutting and QC assistant** with both a **C language core engine** and a **Python machine-learning pipeline**. By adding a **16.3-second delay compensation**, target recovery improved from **84.4% to 97.8%** in simulation, and false solvent tubes dropped from **4 to 0**.
>
> I have been systematically strengthening my fundamentals in C programming and data structures. I truly hope to pursue my master's degree in **Computer Science and Technology** at Guangzhou University. Thank you!

---

## 三、3 道最可能被问到的英文项目追问

### Q1: Why do you want to switch from Pharmaceutical Engineering to Computer Science?
> **参考回答（3 句）**：  
> In my daily lab work, I saw many repetitive and error-prone tasks, such as cutting overlapping peaks and checking sample purity. I realized that algorithms and AI can solve these engineering problems much faster and more reliably than manual trial-and-error. That experience gave me a clear motivation and a real domain advantage for studying Computer Science.

### Q2: What did you actually implement by yourself in this project?
> **参考回答（3 句）**：  
> I defined the full workflow based on my real experience with Waters 2489, Shimadzu HPLC, and LC-MS. I implemented and studied the core cutting algorithm in C—using moving-average filtering, baseline subtraction, a state machine, and a 16.3-second delay compensation. I also used Python and scikit-learn to compare classifiers and run ablation experiments on six peak features.

### Q3: What is the biggest limitation of your project?
> **参考回答（3 句）**：  
> First, our current curves are anonymized simulated data, so the 100% test accuracy is optimistic compared with real noisy instruments. Second, for closely overlapping shoulder peaks, UV-only valley cutting still gave 79% pooled purity. Next, I plan to test on noisier real-world data and combine mass-spectrometry triggers with better peak deconvolution.

### 高频英文单词速记（别读错！）
- **Reversed-phase preparative HPLC**：反相制备液相色谱（可简称 `RP-Prep HPLC`）
- **Fraction cutting**：切管收集
- **Delay compensation**：延迟补偿
- **Overload / flat-top peak**：过载 / 平头峰
- **Shoulder peak**：肩峰
- **Ablation study**：消融实验
- **Cross-validation**：交叉验证
