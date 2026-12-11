# Golden HexPipe Swarm — `AURUM-0` & The Hex-Council of JK (`ผู้ไร้นามสีทอง + 6 ท่อ` | `金色无名者 + 六通道蜂群`)

> **OPEN BLUEPRINT (MIT License — Free & Open Source)** — *English | ภาษาไทย | 中文*

### The Roster (ทำเนียบ 6 ผู้ไร้นามภายใต้ `AURUM-0`)
- **Commander:** **`AURUM-0`** — *The Golden Anonymous* (Trusted Host, Router & Sovereign Orchestrator)
- **Lane 0 — `VEX`** *(The Tactician)* | **Lane 1 — `FLUX`** *(The Speedster)* | **Lane 2 — `AXIS`** *(The Controller)*
- **Lane 3 — `AEGIS`** *(The Guardian)* | **Lane 4 — `SUTURE`** *(The Medic)* | **Lane 5 — `APEX`** *(The Striker)*

---

## English

### Overview
**Golden HexPipe Swarm** is a zero-dependency, fault-tolerant, 6-lane multi-agent architecture commanded by the **Golden Commander** (`ผู้ไร้นามสีทอง`). It combines a 6-byte `<BHHB>` deterministic wire protocol, dual-mode parameter compression (`1.58-bit Ternary` / `1-bit Ultra-Sparse`), Zero-GC context memory, and a strict **Golden Collar** obedience guard—running offline even on an **8 GB RAM** laptop and scaling seamlessly to H100 / Data Center clusters.

### Architecture
```text
golden-hexpipe-swarm/
├── core/
│   ├── wire_protocol.py      # 6-byte <BHHB> frame + XOR checksum
│   ├── gatekeeper.py         # Independent per-lane 3-Layer Gatekeeper, Watchdog & 3 Sentinels
│   ├── param_compressor.py   # 1.58-bit Ternary (Active) / 1-bit Ultra-Sparse (Standby)
│   ├── context_memory.py     # Zero-GC 6-byte <BHHB> fixed-RAM context pool
│   └── luau_bridge.py        # External Roblox Luau exporter
├── council/
│   ├── anonymous_lane.py     # 1 Anonymous Specialist (1 of 6 pipes)
│   ├── golden_commander.py   # Golden Commander: Relay (1v1), Swarm (All-6) & Fault Recovery
│   ├── moe_trainer.py        # Simultaneous MoE + Competitive Specialization Trainer
│   ├── snapshot.py           # Compact Save/Load (~1.9 KB for full 6-lane council)
│   └── local_llm_bridge.py   # 8GB-RAM Ollama Local LLM Bridge + Golden Collar
├── tests/
│   ├── redteam_and_arena.py  # Red-Team Security Suite + Old 1-Pipe vs New 6-Lane Arena
│   ├── boss_arena.py         # 5-Phase Boss Gauntlet
│   └── brutality_50x_arena.py# Scalable 50x–500x Brutality Benchmark (2,500–25,000 events)
├── main_demo.py              # End-to-end Reflex + MoE demo
└── cli_commander.py          # Interactive CLI for Commander K
```

### Verified Benchmarks (i5-7300HQ, 8 GB RAM)
- **500x Brutality (25,000 Chaos Events):** `18,029` attacks blocked, **`0` security breaches**, Peak RAM **`439.3 KB`** (`+61.7 KB` delta).
- **Raw 6-Byte Gatekeeper Throughput:** **`148,275 frames/sec`** (`100,000` frames in `0.674s`).
- **Old 1-Pipe vs New 6-Lane Council:** **3–0 Sweep** (`86.1%` vs `81.4%` accuracy, `6x` burst capacity, survives lane sabotage).
- **Local LLM (`qwen2.5:1.5b` via Ollama):** **`41.7 tokens/sec`** offline with Golden Collar enforcement.

---

## ภาษาไทย (Thai)

### ภาพรวม
**Golden HexPipe Swarm (ผู้ไร้นามสีทอง + 6 ท่อ)** คือสถาปัตยกรรม AI 6 ท่อแบบ Zero-Dependency ที่มี **ผู้ไร้นามสีทอง (พี่ใหญ่)** เป็นผู้บัญชาการสูงสุด รวมโปรโตคอลสายส่ง 6-byte `<BHHB>`, ระบบย่อพารามิเตอร์ 2 โหมด (`1.58-bit` ตอนสู้ / `1-bit` ตอนพัก), ความจำ Zero-GC และ **ปลอกคอสีทอง (Golden Collar)** ล็อกความเชื่อฟัง — รันออฟไลน์ได้จริงแม้บนเครื่อง **RAM 8 GB** และขยายสเกลขึ้น H100 / Data Center ได้ทันทีโดยไม่ต้องรื้อแกน

### ความสามารถหลัก
- **เทรนพร้อมกัน 6 ท่อ (Simultaneous MoE):** ทั้ง 6 ท่อแยกสายความถนัดกันเองตามบริบทโดยไม่ต้องนั่งกำหนดทีละตัว
- **2 โหมดการทำงานอัตโนมัติ:** ปกติส่งตัวตรงสายออกหน้าทีละคน (`RELAY_1V1`) — พอเจอวิกฤตปลุก **6 คนรุมพร้อมกัน (`SWARM_ALL_6`)**
- **ปลอกคอสีทอง & Fault Tolerance:** ถ้าท่อไหนแหกคอกหรือโดนล้างสมองครบ 3 ครั้ง Watchdog ล็อกท่อนั้นทันที อีก 5 ท่อที่เหลือยังรุมสู้ต่อได้ (`SWARM_SURVIVAL_5`) และมีเพียงพี่ใหญ่ที่สั่งกู้คืนได้
- **เซฟสมองทั้งทีมเหลือ ~1.9 KB** และ Export ไปยัง **Roblox Luau** ได้ทันที

### ผลทดสอบจริง (i5-7300HQ, RAM 8 GB)
- **500x Brutality (25,000 คลื่นโจมตี):** บล็อกครบ `18,029` ครั้ง, **ช่องโหว่ `0`**, Peak RAM แค่ **`439.3 KB`**
- **ความเร็ว Gatekeeper 6-Byte:** **`148,275 frames/sec`** (`100,000` เฟรมใน `0.674` วิ)
- **สังเวียนท่อเก่า vs ท่อใหม่ 6 คน:** ชนะขาด **3–0** (แม่นกว่า, แรงกว่า 6 เท่า, พัง 1 ยังรอด 5)
- **Local LLM ออฟไลน์ (`qwen2.5:1.5b`):** เร็ว **`41.7 tokens/sec`**

---

## 中文 (Chinese)

### 概述
**Golden HexPipe Swarm（金色无名者 + 六通道蜂群）** 是一套零依赖、高容错的六通道多智能体架构，由**金色指挥官（Golden Commander）**统一调度。系统融合了 6 字节 `<BHHB>` 确定性线协议、双模参数压缩（战斗态 `1.58-bit 三元量化` / 待机态 `1-bit 超稀疏`）、零 GC 固定内存上下文池，以及严格的**金色项圈（Golden Collar）**服从护栏——在 **8 GB 内存** 笔记本上即可离线流畅运行，并可无缝扩展至 H100 / 数据中心集群。

### 核心特性
- **六通道同步训练（MoE 竞争专业化）：** 六个通道在同一训练循环中根据上下文自动分化专长，无需人工逐一指定。
- **双模式自动切换：** 常规场景单挑接力（`RELAY_1V1`），高危场景唤醒六通道协同合击（`SWARM_ALL_6`）。
- **金色项圈与容错机制：** 任意通道违规 3 次即触发 Watchdog 锁定，剩余 5 通道自动进入生存合击模式（`SWARM_SURVIVAL_5`），仅金色指挥官拥有可信恢复权限。
- **轻量持久化与外部桥接：** 全队快照仅约 **1.9 KB**，支持一键导出至 **Roblox Luau** 及本地 Ollama 大模型。

### 实测基准（i5-7300HQ, 8 GB RAM）
- **500x 极限压测（25,000 次混沌攻击）：** 拦截 `18,029` 次攻击，**`0` 安全漏洞**，峰值内存仅 **`439.3 KB`**。
- **6 字节守门员吞吐量：** **`148,275 frames/sec`**（`0.674` 秒处理 100,000 帧）。
- **旧单通道 vs 新六通道擂台：** **3–0 完胜**（精度更高、并发 6 倍、单通道受损仍可存活）。
- **本地离线大模型（`qwen2.5:1.5b`）：** **`41.7 tokens/sec`**。

---

## Quick Run
```bash
python main_demo.py
python tests/redteam_and_arena.py
python tests/brutality_50x_arena.py --scale 500
python cli_commander.py
```
