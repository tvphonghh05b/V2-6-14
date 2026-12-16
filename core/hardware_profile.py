import ctypes
import os
import re
import subprocess
import sys
from typing import Any, Dict, List, Optional, Tuple


RAM_PROFILES: Dict[str, Dict[str, Any]] = {
    "8gb_eco": {
        "id": "8gb_eco",
        "label": "8 GB RAM — Eco & Fast (Chống tràn RAM, tối ưu model 1.5B–4B)",
        "short_label": "8 GB Eco",
        "num_ctx": 4096,
        "num_predict": 1536,
        "keep_alive": "3m",
        "max_loaded_models": 1,
        "num_parallel": 1,
        "kv_cache_type": "q8_0",
        "flash_attention": True,
        "history_turns": 4,
        "history_char_cap": 1600,
        "rag_max_chars": 2600,
        "rag_top_k": 4,
        "attach_total_budget": 12000,
        "project_files_budget": 6500,
        "default_code_model": "qwen2.5-coder:3b",
        "default_general_model": "qwen2.5:3b",
    },
    "16gb_balanced": {
        "id": "16gb_balanced",
        "label": "16 GB RAM — Balanced (8K Context, tối ưu model 7B–8B)",
        "short_label": "16 GB Balanced",
        "num_ctx": 8192,
        "num_predict": 2560,
        "keep_alive": "5m",
        "max_loaded_models": 1,
        "num_parallel": 1,
        "kv_cache_type": "q8_0",
        "flash_attention": True,
        "history_turns": 6,
        "history_char_cap": 2800,
        "rag_max_chars": 4800,
        "rag_top_k": 5,
        "attach_total_budget": 24000,
        "project_files_budget": 11000,
        "default_code_model": "qwen3-coder:8b",
        "default_general_model": "gemma4",
    },
    "32gb_pro": {
        "id": "32gb_pro",
        "label": "32 GB+ RAM — Pro (16K Context, model 14B–32B)",
        "short_label": "32 GB+ Pro",
        "num_ctx": 16384,
        "num_predict": 4096,
        "keep_alive": "10m",
        "max_loaded_models": 2,
        "num_parallel": 2,
        "kv_cache_type": "q8_0",
        "flash_attention": True,
        "history_turns": 10,
        "history_char_cap": 4000,
        "rag_max_chars": 7000,
        "rag_top_k": 6,
        "attach_total_budget": 36000,
        "project_files_budget": 16000,
        "default_code_model": "qwen3-coder:30b",
        "default_general_model": "gemma4",
    },
}

RAM_PROFILE_CHOICES: List[Tuple[str, str]] = [
    ("auto", "Tự động theo RAM máy tính (Khuyên dùng)"),
    ("8gb_eco", RAM_PROFILES["8gb_eco"]["label"]),
    ("16gb_balanced", RAM_PROFILES["16gb_balanced"]["label"]),
    ("32gb_pro", RAM_PROFILES["32gb_pro"]["label"]),
]


def detect_system_ram_gb() -> float:
    """Detect total physical RAM in GB using pure stdlib (Windows / Linux / macOS)."""
    try:
        if os.name == "nt":
            class _MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            st = _MEMORYSTATUSEX()
            st.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
                return round(st.ullTotalPhys / (1024 ** 3), 1)
        elif sys.platform == "darwin":
            out = subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True, timeout=2).strip()
            return round(int(out) / (1024 ** 3), 1)
        elif os.path.isfile("/proc/meminfo"):
            with open("/proc/meminfo", "r", encoding="utf-8", errors="replace") as f:
                for ln in f:
                    if ln.startswith("MemTotal:"):
                        kb = int(ln.split()[1])
                        return round(kb / (1024 ** 2), 1)
    except Exception:
        pass
    return 8.0


def detect_available_ram_gb() -> float:
    """Detect currently available physical RAM in GB (best-effort)."""
    try:
        if os.name == "nt":
            class _MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            st = _MEMORYSTATUSEX()
            st.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
                return round(st.ullAvailPhys / (1024 ** 3), 1)
        elif os.path.isfile("/proc/meminfo"):
            with open("/proc/meminfo", "r", encoding="utf-8", errors="replace") as f:
                for ln in f:
                    if ln.startswith("MemAvailable:"):
                        kb = int(ln.split()[1])
                        return round(kb / (1024 ** 2), 1)
    except Exception:
        pass
    return 0.0


def detect_cpu_cores() -> int:
    try:
        return max(2, int(os.cpu_count() or 4))
    except Exception:
        return 4


def recommended_profile_id_for_ram(ram_gb: Optional[float] = None) -> str:
    gb = detect_system_ram_gb() if ram_gb is None else float(ram_gb)
    if gb <= 10.5:
        return "8gb_eco"
    if gb <= 24.5:
        return "16gb_balanced"
    return "32gb_pro"


def resolve_effective_ram_profile(
    settings: Optional[Dict[str, Any]] = None,
    detected_ram_gb: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Resolve active AI Core memory & performance profile with any user overrides
    (num_ctx, num_thread) from settings['ollama'].
    """
    st = settings or {}
    ol = st.get("ollama") or {}
    ram_gb = detect_system_ram_gb() if detected_ram_gb is None else float(detected_ram_gb)

    req_id = str(ol.get("ram_profile", "auto") or "auto").strip().lower()
    eff_id = req_id if req_id in RAM_PROFILES else recommended_profile_id_for_ram(ram_gb)

    prof = dict(RAM_PROFILES[eff_id])
    prof["requested_profile"] = req_id
    prof["detected_ram_gb"] = ram_gb
    prof["cpu_cores"] = detect_cpu_cores()

    try:
        custom_ctx = int(ol.get("num_ctx", 0) or 0)
        if 1024 <= custom_ctx <= 65536:
            prof["num_ctx"] = custom_ctx
    except Exception:
        pass

    try:
        custom_thr = int(ol.get("num_thread", 0) or 0)
    except Exception:
        custom_thr = 0
    if custom_thr > 0:
        prof["num_thread"] = max(1, min(64, custom_thr))
    else:
        cores = prof["cpu_cores"]
        if eff_id == "8gb_eco":
            prof["num_thread"] = max(2, min(6, cores - 1 if cores > 2 else cores))
        else:
            prof["num_thread"] = max(2, cores - 2 if cores > 4 else cores)

    return prof


def is_embedding_model_name(model_name: str) -> bool:
    low = (model_name or "").strip().lower()
    return any(k in low for k in ("embed", "bge-", "mxbai", "snowflake-arctic-embed", "all-minilm"))


def is_coder_model_name(model_name: str) -> bool:
    low = (model_name or "").strip().lower()
    return any(k in low for k in ("coder", "codellama", "starcoder", "deepseek-coder", "devstral", "codegemma"))


def is_vision_model_name(model_name: str) -> bool:
    """Return True if an Ollama model supports multimodal image / screenshot understanding."""
    low = (model_name or "").strip().lower()
    if not low or is_embedding_model_name(low):
        return False
    if low.startswith("gemma3:1b") or low.startswith("gemma3:270m"):
        return False
    vision_markers = (
        "gemma3", "gemma4", "llava", "bakllava", "minicpm-v",
        "qwen2.5vl", "qwen2-vl", "qwen3-vl", "llama3.2-vision",
        "moondream", "pixtral", "granite3.2-vision", "-vision", "vl:",
    )
    return any(k in low for k in vision_markers)


def smart_select_ollama_model(
    installed_models: List[str],
    configured_model: str,
    work_mode: str = "general_expert",
    settings: Optional[Dict[str, Any]] = None,
    has_images: bool = False,
) -> str:
    """
    Smart Task-Based Model Router for Ollama:
    - Always skips embedding-only models (e.g. nomic-embed-text).
    - If smart_routing is enabled AND multiple chat models are installed:
        * software_builder -> prefers an installed coder model (e.g. qwen2.5-coder:3b)
        * general_expert / technical_engineer -> prefers an installed general/Vietnamese model (e.g. qwen2.5:3b / gemma3:4b)
    - Otherwise uses the user's configured model if installed, falling back to first non-embed model.
    """
    chat_models = [m for m in (installed_models or []) if m and not is_embedding_model_name(m)]
    if not chat_models:
        return configured_model or (installed_models[0] if installed_models else "")

    ol_cfg = (settings or {}).get("ollama") or {}
    smart_on = bool(ol_cfg.get("smart_routing", True))

    def _find_exact_or_prefix(target: str) -> Optional[str]:
        t = (target or "").strip()
        if not t:
            return None
        for m in chat_models:
            if m == t:
                return m
        for m in chat_models:
            if m.startswith(t + ":"):
                return m
        return None

    matched_cfg = _find_exact_or_prefix(configured_model)

    def _is_light_8gb_model(name: str) -> bool:
        low = (name or "").lower()
        return any(tag in low for tag in (":0.5b", ":1b", ":1.5b", ":1.7b", ":2b", ":3b", ":4b", "mini", "tiny"))

    def _pick_best(candidates: List[str], prefer_light: bool) -> str:
        if prefer_light:
            lights = [m for m in candidates if _is_light_8gb_model(m)]
            if lights:
                return lights[0]
        return candidates[0]

    eff_prof = resolve_effective_ram_profile(settings)
    prefer_light = (eff_prof.get("id") == "8gb_eco")

    # Priority 0: When images/screenshots are attached, route to an installed Vision model first!
    if has_images:
        vision_models = [m for m in chat_models if is_vision_model_name(m)]
        if vision_models:
            if matched_cfg and matched_cfg in vision_models and (not prefer_light or _is_light_8gb_model(matched_cfg)):
                return matched_cfg
            return _pick_best(vision_models, prefer_light)

    if smart_on and len(chat_models) >= 2:
        coder_models = [m for m in chat_models if is_coder_model_name(m)]
        general_models = [m for m in chat_models if not is_coder_model_name(m)]

        if work_mode == "software_builder" and coder_models:
            if matched_cfg and matched_cfg in coder_models and (not prefer_light or _is_light_8gb_model(matched_cfg)):
                return matched_cfg
            return _pick_best(coder_models, prefer_light)
        if work_mode in ("general_expert", "technical_engineer") and general_models:
            if matched_cfg and matched_cfg in general_models and (not prefer_light or _is_light_8gb_model(matched_cfg)):
                return matched_cfg
            return _pick_best(general_models, prefer_light)

    if matched_cfg:
        if smart_on and prefer_light and not _is_light_8gb_model(matched_cfg):
            light_alt = [m for m in chat_models if _is_light_8gb_model(m)]
            if light_alt:
                return light_alt[0]
        return matched_cfg
    return _pick_best(chat_models, prefer_light)


def estimate_chat_context_tokens(
    chat_history: List[Dict[str, Any]],
    prompt: str = "",
    attached_files: Optional[List[str]] = None,
    project_files: Optional[Dict[str, str]] = None,
    settings: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Estimate prompt/context token utilization against the active RAM profile's num_ctx
    (fast zero-dependency heuristic: ~3.6 chars/token for mixed Vietnamese/English/Code).
    """
    prof = resolve_effective_ram_profile(settings)
    max_ctx = max(1024, int(prof.get("num_ctx", 4096) or 4096))
    hist_turns = int(prof.get("history_turns", 4) or 4)
    char_cap = int(prof.get("history_char_cap", 1600) or 1600)

    total_chars = 950
    for msg in (chat_history or [])[-hist_turns:]:
        txt = str(msg.get("content", "") or "")
        total_chars += min(len(txt), char_cap) + 40
    total_chars += len((prompt or "").strip())

    att_list = list(attached_files or [])
    if att_list:
        att_budget = int(prof.get("attach_total_budget", 12000) or 12000)
        est_att = 0
        for p in att_list:
            ext = os.path.splitext(str(p or ""))[1].lower()
            if ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"):
                est_att += 1200
            elif p and os.path.isfile(p):
                try:
                    est_att += min(os.path.getsize(p), att_budget)
                except Exception:
                    est_att += 2000
        total_chars += min(est_att, att_budget)

    if project_files:
        proj_budget = int(prof.get("project_files_budget", 6500) or 6500)
        proj_chars = sum(min(len(str(v or "")), 3000) for v in project_files.values())
        total_chars += min(proj_chars, proj_budget)

    used_tokens = max(1, int(total_chars / 3.6))
    pct = min(100, int(round((used_tokens / max_ctx) * 100)))
    level = "high" if pct >= 85 else ("warn" if pct >= 65 else "ok")
    return {
        "used_tokens": used_tokens,
        "max_tokens": max_ctx,
        "pct": pct,
        "level": level,
        "history_count": len(chat_history or []),
    }


def condense_chat_history(
    chat_history: List[Dict[str, str]],
    keep_last: int = 4,
) -> Tuple[List[Dict[str, str]], int]:
    """
    Fast, 100% offline, zero-RAM extractive history condenser for 8 GB RAM laptops.
    Compresses older turns into a concise structured summary while keeping the most recent
    `keep_last` messages untouched. Returns (new_history, condensed_msg_count).
    """
    msgs = list(chat_history or [])
    if len(msgs) <= keep_last + 1:
        return msgs, 0

    older = msgs[:-keep_last]
    recent = msgs[-keep_last:]

    bullets: List[str] = []
    for m in older:
        role = "Người dùng" if m.get("role") == "user" else "AI"
        raw = str(m.get("content", "") or "").strip()
        if not raw:
            continue
        cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL | re.IGNORECASE)
        cleaned = re.sub(r"```[\s\S]*?```", "[đoạn mã đã xử lý]", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if cleaned:
            bullets.append(f"- **{role}:** {cleaned[:180]}{'…' if len(cleaned) > 180 else ''}")

    if not bullets:
        return recent, len(older)

    summary_text = (
        f"### 🗜 Tóm tắt ngữ cảnh ({len(older)} tin nhắn cũ đã nén để tiết kiệm RAM 8 GB)\n\n"
        + "\n".join(bullets[-12:])
    )
    summary_msg = {
        "role": "assistant",
        "content": summary_text,
        "tag": f"Compressed • {len(older)} tin",
    }
    return [summary_msg] + recent, len(older)

