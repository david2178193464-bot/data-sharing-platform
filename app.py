# -*- coding: utf-8 -*-
"""
数据共享平台 · Streamlit 单页应用
------------------------------------------------------------------
前台：按模块 / 子分类逐级浏览 → 点击文件跳转百度网盘分享页（在线浏览或下载）
后台：管理员登录后，在网页上直接维护「分类树」和「资料条目」
存储：data/catalog.json
      - 本地运行时：直接读写本地文件
      - 部署到 Streamlit Community Cloud 后：通过 GitHub Contents API 自动提交，
        刷新 / 休眠重启后数据依然保留（需在 App Secrets 中配置 [github]）
"""
from __future__ import annotations

import base64
import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

import requests
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data" / "catalog.json"
DEFAULT_TITLE = "数据共享平台"
DEFAULT_SUBTITLE = "法规 · 规范标准 · 图集 · 规章制度 · 培训资源 · 标准化"
CN_TZ = timezone(timedelta(hours=8))

MODULE_ICONS = {
    "法规": "⚖️",
    "规范标准": "📐",
    "图集": "🗺️",
    "规章制度": "📋",
    "培训资源": "🎓",
    "标准化": "✅",
}

st.set_page_config(
    page_title="数据共享平台",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------------------
# 全局样式
# ---------------------------------------------------------------------------
CSS = """
<style>
  :root{
    --brand:#1d4ed8; --navy:#0f2a5c; --ink:#16233b; --muted:#6a788e;
    --line:#e3e9f2; --card:#ffffff; --bg:#f2f5fb;
  }
  html, body, .stApp { background: var(--bg) !important; }
  .stApp { font-family: "Microsoft YaHei","PingFang SC","Noto Sans SC","Segoe UI",sans-serif; color: var(--ink); }
  header[data-testid="stHeader"], [data-testid="stToolbar"], #MainMenu, footer { display: none !important; }
  [data-testid="stSidebar"] { display: none !important; }
  .block-container { max-width: 1180px !important; padding-top: 1.1rem !important; padding-bottom: 3.5rem !important; }

  /* 顶部栏 */
  .topbar-brand { font-size: 1.15rem; font-weight: 800; color: var(--navy); letter-spacing: .5px; display:flex; align-items:baseline; gap:10px; padding-top:2px; }
  .topbar-brand small { font-size: .66rem; letter-spacing: 2.5px; color: #93a2b8; font-weight: 600; }
  div[class*="st-key-open_login"] button, div[class*="st-key-logout_btn"] button {
    background:#fff; border:1px solid var(--line); color: var(--navy); font-weight:700; border-radius: 10px; height: 40px;
  }
  div[class*="st-key-open_login"] button:hover, div[class*="st-key-logout_btn"] button:hover { border-color: var(--brand); color: var(--brand); }

  /* 英雄区 */
  .hero { position:relative; overflow:hidden; background: linear-gradient(118deg, #0d2559 0%, #15409c 52%, #2f6bf0 100%);
          border-radius: 22px; padding: 30px 36px 28px; color:#fff; box-shadow: 0 18px 40px rgba(20,60,150,.22); margin: 6px 0 18px; }
  .hero::after { content:""; position:absolute; right:-70px; top:-90px; width:300px; height:300px; border-radius:50%; background:rgba(255,255,255,.07); }
  .hero::before { content:""; position:absolute; right:110px; bottom:-120px; width:220px; height:220px; border-radius:50%; background:rgba(255,255,255,.05); }
  .hero .eyebrow { display:inline-block; font-size:.72rem; letter-spacing:3px; padding:3px 12px; border:1px solid rgba(255,255,255,.38);
                   border-radius:999px; color:rgba(255,255,255,.88); margin-bottom:12px; }
  .hero h1 { font-size: 2.0rem; font-weight: 800; margin: 0 0 8px; letter-spacing: 2px; color:#fff !important; line-height:1.25; }
  .hero p { margin:0; font-size:.95rem; color:rgba(255,255,255,.82); letter-spacing:.5px; }

  /* 搜索框 */
  div[data-testid="stTextInput"] input { background:#fff; border-radius: 12px; border:1px solid var(--line); padding: 0.68rem 0.9rem;
        font-size:.95rem; color:var(--ink); box-shadow: 0 4px 14px rgba(15,42,92,.04); }
  div[data-testid="stTextInput"] input:focus { border-color: var(--brand); box-shadow: 0 0 0 3px rgba(29,78,216,.12); }

  /* 模块卡片按钮 */
  div[class*="st-key-modbtn_"] button { width:100%; height: 84px; background:#fff; border:1px solid var(--line); border-radius: 16px;
        color: var(--navy); font-size: 1.12rem; font-weight: 800; letter-spacing: 1px;
        box-shadow: 0 6px 16px rgba(15,42,92,.05); transition: all .15s ease; }
  div[class*="st-key-modbtn_"] button:hover { border-color: var(--brand); color: var(--brand); transform: translateY(-2px); box-shadow: 0 10px 22px rgba(29,78,216,.14); }
  div[class*="st-key-modbtn_"] button p { font-size: 1.12rem; font-weight: 800; letter-spacing: 1px; }

  /* 子分类按钮 */
  div[class*="st-key-catbtn_"] button { width:100%; background:#fff; border:1px solid var(--line); border-radius: 12px; color: var(--ink);
        font-weight: 600; font-size:.92rem; padding: .45rem .6rem; box-shadow: 0 3px 10px rgba(15,42,92,.04); }
  div[class*="st-key-catbtn_"] button:hover { border-color: var(--brand); color: var(--brand); background:#f5f9ff; }

  /* 面包屑 */
  div[class*="st-key-crumbbtn_"] button { border:none; background: transparent; color:#5b6b84; font-weight:600; font-size:.92rem;
        padding: .15rem .45rem; min-height: 30px; }
  div[class*="st-key-crumbbtn_"] button:hover { color: var(--brand); background: rgba(29,78,216,.06); }
  .crumb-sep { color:#a5b2c6; font-weight:700; font-size:.95rem; padding: 0 2px; }

  /* 文件卡片（带边框容器） */
  div[data-testid="stVerticalBlockBorderWrapper"] { background:#fff; border-radius:16px; border:1px solid var(--line);
        box-shadow: 0 5px 16px rgba(15,42,92,.045); }
  .f-title { font-size: 1.0rem; font-weight: 700; color: var(--ink); line-height: 1.55; }
  .f-meta { margin-top: 4px; font-size: .82rem; color: var(--muted); line-height: 1.7; }
  .pill { display:inline-block; vertical-align: middle; margin-left: 8px; padding: 1px 10px; border-radius: 999px;
        font-size: .72rem; font-weight: 700; letter-spacing:.5px; }
  .pill-blue { background:#e8f0ff; color:#1d4ed8; }
  .pill-amber { background:#fff3d6; color:#b45309; }
  .code-chip { display:inline-block; background:#eef3fb; border:1px dashed #b9c8e0; color:#173a7a; border-radius: 6px;
        padding: 0 7px; font-weight: 700; letter-spacing: 1px; font-family: Consolas, monospace; font-size: .8rem; }
  .sec-label { font-size: .82rem; font-weight: 700; color: #7a889e; letter-spacing: 1.5px; margin: 4px 0 2px; }
  .section-head { display:flex; align-items:flex-end; justify-content:space-between; margin: 8px 0 12px; }
  .section-head h2 { margin:0; font-size: 1.5rem; font-weight:800; color: var(--navy); letter-spacing: 1px; }
  .section-head .kicker { font-size:.66rem; letter-spacing: 3px; color:#8fa0b8; font-weight:700; }
  .section-head .count { font-size:.85rem; color: var(--muted); background:#fff; border:1px solid var(--line); padding: 4px 12px; border-radius:999px; }

  /* 统计条 */
  .stat-strip { display:flex; gap: 14px; margin: 16px 0 14px; }
  .stat-box { flex:1; background:#fff; border:1px solid var(--line); border-radius:16px; padding: 16px 20px; box-shadow: 0 5px 16px rgba(15,42,92,.045); }
  .stat-box .num { font-size: 1.55rem; font-weight: 800; color: var(--navy); line-height:1.2; }
  .stat-box .lab { font-size:.8rem; color: var(--muted); margin-top:2px; letter-spacing:1px; }

  /* 空状态 */
  .empty { background:#fff; border:1px dashed #c8d4e6; border-radius:16px; padding: 42px 20px; text-align:center; color:#7c8aa1; }
  .empty .empty-icon { font-size: 2rem; margin-bottom: 6px; }
  .empty small { display:block; margin-top:4px; color:#a3aec0; font-size:.8rem; }

  /* 使用说明 */
  .guide-card { background:#fff; border:1px solid var(--line); border-radius:16px; padding: 18px 22px; margin-top: 4px; box-shadow: 0 5px 16px rgba(15,42,92,.04); }
  .guide-title { font-weight:800; color:var(--navy); font-size:1.0rem; margin-bottom: 10px; letter-spacing: 1px; }
  .guide-steps { display:flex; gap: 18px; flex-wrap: wrap; }
  .guide-step { flex:1; min-width: 220px; display:flex; gap:10px; align-items:flex-start; }
  .step-no { flex:0 0 26px; height:26px; line-height:26px; text-align:center; border-radius:50%; background:#e8f0ff; color:#1d4ed8; font-weight:800; font-size:.85rem; }
  .guide-step b { font-size:.9rem; color: var(--ink); }
  .guide-step p { margin: 2px 0 0; font-size:.8rem; color: var(--muted); line-height:1.6; }

  /* 管理后台 */
  .admin-head { background: linear-gradient(118deg,#14213d,#1e3a7a); color:#fff; border-radius: 18px; padding: 22px 28px; margin: 6px 0 14px; }
  .admin-head h2 { margin:0 0 4px; font-size: 1.45rem; color:#fff !important; }
  .admin-head p { margin:0; color: rgba(255,255,255,.75); font-size:.88rem; }
  .tree-card { background:#fff; border:1px solid var(--line); border-radius: 14px; padding: 12px 16px; }
  .tree-list { margin: 2px 0 2px 0; padding-left: 18px; list-style: none; }
  .tree-card > .tree-list { padding-left: 2px; }
  .tree-list li { margin: 4px 0; font-size:.9rem; color: var(--ink); }
  .tree-name { font-weight: 600; }
  .tree-cnt { display:inline-block; margin-left:6px; padding: 0 8px; border-radius:999px; background:#eef3fb; color:#4b6a9b; font-size:.72rem; font-weight:700; }
  .tree-list li::before { content:"▸ "; color:#9fb0c8; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# 基础工具：时间 / 密码 / 数据读写
# ---------------------------------------------------------------------------
def now_str() -> str:
    return datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def hash_password(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def load_catalog() -> dict:
    if DATA_FILE.exists():
        try:
            data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            data.setdefault("meta", {})
            data.setdefault("admin", {"username": "ctgs888888", "password_hash": hash_password("12345678")})
            data.setdefault("tree", [])
            data.setdefault("files", [])
            return data
        except Exception:
            pass
    return {
        "meta": {"title": DEFAULT_TITLE, "subtitle": DEFAULT_SUBTITLE, "updated_at": "", "version": 1},
        "admin": {"username": "ctgs888888", "password_hash": hash_password("12345678")},
        "tree": [],
        "files": [],
    }


def get_github_cfg():
    """从 st.secrets 读取 GitHub 同步配置；未配置时返回 None。"""
    try:
        gh = st.secrets.get("github")
    except Exception:
        return None
    if not gh:
        return None
    token = str(gh.get("token", "")).strip()
    repo = str(gh.get("repo", "")).strip()
    if not token or not repo:
        return None
    return {
        "token": token,
        "repo": repo,
        "branch": str(gh.get("branch", "main")).strip() or "main",
        "path": str(gh.get("path", "data/catalog.json")).strip() or "data/catalog.json",
    }


def github_commit(gh: dict, text: str) -> None:
    """通过 GitHub Contents API 提交 data/catalog.json。"""
    url = f"https://api.github.com/repos/{gh['repo']}/contents/{gh['path']}"
    headers = {
        "Authorization": f"Bearer {gh['token']}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    r = requests.get(url, headers=headers, params={"ref": gh["branch"]}, timeout=20)
    sha = None
    if r.status_code == 200:
        sha = r.json().get("sha")
    elif r.status_code != 404:
        raise RuntimeError(f"读取仓库文件失败（HTTP {r.status_code}）：{r.text[:120]}")
    payload = {
        "message": f"chore(catalog): 网页后台更新 {now_str()}",
        "content": base64.b64encode(text.encode("utf-8")).decode("ascii"),
        "branch": gh["branch"],
    }
    if sha:
        payload["sha"] = sha
    r = requests.put(url, headers=headers, json=payload, timeout=30)
    if r.status_code not in (200, 201):
        raise RuntimeError(f"提交失败（HTTP {r.status_code}）：{r.text[:160]}")


def save_catalog(catalog: dict) -> tuple[str, str]:
    """
    保存数据。
    返回 (status, message)：
      ok         -> 已持久化（本地模式写本地文件；云端模式已同步 GitHub）
      local_only -> 写入了当前运行环境的本地文件，但 GitHub 同步失败（云端重启后会丢）
      failed     -> 本地写入也失败
    """
    catalog.setdefault("meta", {})["updated_at"] = now_str()
    text = json.dumps(catalog, ensure_ascii=False, indent=2)

    local_ok, local_err = True, ""
    try:
        DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        DATA_FILE.write_text(text, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        local_ok, local_err = False, str(exc)

    gh = get_github_cfg()
    if gh:
        try:
            github_commit(gh, text)
            return "ok", "已保存并同步到 GitHub 仓库"
        except Exception as exc:  # noqa: BLE001
            return ("local_only" if local_ok else "failed"), f"GitHub 同步失败：{exc}"

    if local_ok:
        return "ok", "已保存到本地数据文件"
    return "failed", f"本地写入失败：{local_err}"


# ---------------------------------------------------------------------------
# 分类树工具
# ---------------------------------------------------------------------------
def walk(nodes, trail=()):
    for n in nodes:
        yield n, trail
        yield from walk(n.get("children", []), trail + (n,))


def find_node(nodes, node_id):
    for n, _ in walk(nodes):
        if n.get("id") == node_id:
            return n
    return None


def path_nodes(nodes, node_id) -> list:
    def dfs(ns, trail):
        for n in ns:
            t = trail + [n]
            if n.get("id") == node_id:
                return t
            got = dfs(n.get("children", []), t)
            if got:
                return got
        return None

    return dfs(nodes, []) or []


def path_names(catalog, node_id) -> list[str]:
    names = [n["name"] for n in path_nodes(catalog.get("tree", []), node_id)]
    return names or ["未分类"]


def subtree_ids(node) -> list[str]:
    ids = [node["id"]]
    for c in node.get("children", []):
        ids.extend(subtree_ids(c))
    return ids


def collect_files(catalog, node_id, include_children=True) -> list[dict]:
    node = find_node(catalog.get("tree", []), node_id)
    if not node:
        return []
    ids = set(subtree_ids(node)) if include_children else {node_id}
    files = [f for f in catalog.get("files", []) if f.get("cat_id") in ids]
    return sorted(files, key=lambda f: str(f.get("name", "")))


def siblings_of(nodes, node_id) -> list[dict]:
    """返回与 node_id 同级的节点列表（包含自己）。"""
    if any(n.get("id") == node_id for n in nodes):
        return nodes
    for n in nodes:
        got = siblings_of(n.get("children", []), node_id)
        if got:
            return got
    return []


def remove_node(nodes, node_id) -> bool:
    for i, n in enumerate(nodes):
        if n.get("id") == node_id:
            nodes.pop(i)
            return True
        if remove_node(n.get("children", []), node_id):
            return True
    return False


def module_icon(name: str) -> str:
    return MODULE_ICONS.get(name, "📁")


# ---------------------------------------------------------------------------
# 通用 UI 小工具
# ---------------------------------------------------------------------------
def flash(kind: str, msg: str) -> None:
    st.session_state["_flash"] = (kind, msg)


def show_flash() -> None:
    item = st.session_state.pop("_flash", None)
    if not item:
        return
    kind, msg = item
    {"success": st.success, "warning": st.warning, "error": st.error, "info": st.info}.get(kind, st.info)(msg)


def notify_save(status: str, msg: str) -> None:
    if status == "ok":
        flash("success", f"保存成功：{msg}")
    elif status == "local_only":
        flash(
            "warning",
            f"已写入当前运行环境，但云端同步失败：{msg}。部署到 Streamlit Cloud 后，这种状态下修改在休眠重启后会丢失，请检查 Secrets 中的 GitHub 配置。",
        )
    else:
        flash("error", f"保存失败：{msg}")


def init_state() -> None:
    defaults = {
        "path_ids": [],
        "is_admin": False,
        "show_login": False,
        "view": "site",
        "kw": "",
        "incl_sub": True,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def _clear_search() -> None:
    st.session_state["kw"] = ""


# ---------------------------------------------------------------------------
# 顶部栏
# ---------------------------------------------------------------------------
def render_topbar(catalog: dict) -> None:
    title = catalog.get("meta", {}).get("title") or DEFAULT_TITLE
    c1, c2 = st.columns([7.5, 2.5], vertical_alignment="center")
    with c1:
        st.markdown(
            f'<div class="topbar-brand">📚 <span>{escape(title)}</span>'
            f'<small>DATA SHARING PLATFORM</small></div>',
            unsafe_allow_html=True,
        )
    with c2:
        if st.session_state.is_admin:
            a, b = st.columns(2, gap="small")
            with a:
                label = "🖥 返回前台" if st.session_state.view == "admin" else "🛠 管理后台"
                if st.button(label, key="open_login", width="stretch"):
                    st.session_state.view = "site" if st.session_state.view == "admin" else "admin"
                    st.rerun()
            with b:
                if st.button("退出登录", key="logout_btn", width="stretch"):
                    st.session_state.is_admin = False
                    st.session_state.view = "site"
                    flash("info", "已退出管理员模式。")
                    st.rerun()
        else:
            if st.button("🔐 管理员入口", key="open_login", width="stretch"):
                st.session_state.show_login = True
                st.rerun()


# ---------------------------------------------------------------------------
# 前台：文件卡片 / 列表 / 导航
# ---------------------------------------------------------------------------
def render_file_card(f: dict, catalog: dict) -> None:
    name = escape(str(f.get("name", "未命名")))
    p = " › ".join(path_names(catalog, f.get("cat_id")))
    meta = [f"📁 {escape(p)}"]
    if f.get("code"):
        meta.append(f"编号：{escape(str(f['code']))}")
    if f.get("year"):
        meta.append(f"{escape(str(f['year']))} 年")
    meta_html = "　·　".join(meta)

    extra = []
    if f.get("pwd"):
        extra.append(f"提取码：<span class='code-chip'>{escape(str(f['pwd']))}</span>")
    if f.get("note"):
        extra.append(f"备注：{escape(str(f['note']))}")
    extra_html = ("<div class='f-meta'>" + "　·　".join(extra) + "</div>") if extra else ""

    access = f.get("access", "download")
    badge = (
        "<span class='pill pill-amber'>仅在线浏览</span>"
        if access == "preview"
        else "<span class='pill pill-blue'>可下载</span>"
    )
    html_block = (
        f"<div class='f-title'>{name}{badge}</div>"
        f"<div class='f-meta'>{meta_html}</div>{extra_html}"
    )

    with st.container(border=True):
        c1, c2 = st.columns([7.5, 2.4], vertical_alignment="center", gap="medium")
        with c1:
            st.markdown(html_block, unsafe_allow_html=True)
        with c2:
            url = str(f.get("url", "")).strip()
            if not url:
                st.button("暂无链接", key=f"nourl_{f['id']}", disabled=True, width="stretch")
            elif access == "preview":
                st.link_button(
                    "🌐 在线浏览",
                    url,
                    key=f"link_{f['id']}",
                    type="secondary",
                    width="stretch",
                    help="在新标签页打开百度网盘分享页，输入提取码后在线查看",
                )
            else:
                st.link_button(
                    "⬇ 前往百度网盘下载",
                    url,
                    key=f"link_{f['id']}",
                    type="primary",
                    width="stretch",
                    help="在新标签页打开百度网盘分享页，输入提取码后即可下载",
                )


def empty_state(text: str = "该分类下暂无资料", sub: str = "管理员可登录后，在「管理后台 → 文件管理」中添加资料") -> None:
    st.markdown(
        f'<div class="empty"><div class="empty-icon">🗂️</div><div>{escape(text)}</div>'
        f"<small>{escape(sub)}</small></div>",
        unsafe_allow_html=True,
    )


def render_breadcrumb(catalog: dict, trail: list[dict]) -> None:
    labels = ["🏠 首页"] + [n["name"] for n in trail]
    targets = [[]] + [[n["id"] for n in trail[: i + 1]] for i in range(len(trail))]
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        for i, (lbl, tgt) in enumerate(zip(labels, targets)):
            if i > 0:
                st.markdown("<span class='crumb-sep'>›</span>", unsafe_allow_html=True)
            if st.button(lbl, key=f"crumbbtn_{i}", type="tertiary"):
                st.session_state.path_ids = list(tgt)
                st.rerun()


def render_search(catalog: dict, kw: str) -> None:
    q = kw.lower()
    hits = []
    for f in catalog.get("files", []):
        hay = " ".join(
            [
                str(f.get("name", "")),
                str(f.get("code", "")),
                str(f.get("note", "")),
                " ".join(path_names(catalog, f.get("cat_id"))),
            ]
        ).lower()
        if q in hay:
            hits.append(f)

    c1, c2 = st.columns([8, 2], vertical_alignment="center")
    with c1:
        st.markdown(
            f"<div class='section-head'><div><div class='kicker'>SEARCH</div>"
            f"<h2>搜索「{escape(kw)}」</h2></div>"
            f"<div class='count'>共 {len(hits)} 条结果</div></div>",
            unsafe_allow_html=True,
        )
    with c2:
        st.button("✖ 清除搜索", key="clear_kw", on_click=_clear_search, width="stretch")

    if not hits:
        empty_state(f"没有找到包含「{kw}」的资料", "换个关键词试试，例如标准编号、规范名称的一部分")
        return
    for f in hits:
        render_file_card(f, catalog)


def render_home(catalog: dict) -> None:
    tree = catalog.get("tree", [])
    st.markdown('<div class="sec-label">资料模块 · 点击进入</div>', unsafe_allow_html=True)

    if not tree:
        empty_state("平台还没有任何分类", "管理员登录后可在「管理后台 → 分类管理」中创建分类")
        return

    for i in range(0, len(tree), 3):
        cols = st.columns(3, gap="medium")
        for col, node in zip(cols, tree[i : i + 3]):
            with col:
                label = f"{module_icon(node['name'])}  {node['name']}"
                if st.button(label, key=f"modbtn_{node['id']}", width="stretch"):
                    st.session_state.path_ids = [node["id"]]
                    st.session_state["incl_sub"] = True
                    st.rerun()

    n_files = len(catalog.get("files", []))
    n_nodes = sum(1 for _ in walk(tree))
    updated = catalog.get("meta", {}).get("updated_at") or "—"
    st.markdown(
        '<div class="stat-strip">'
        f'<div class="stat-box"><div class="num">{n_files}</div><div class="lab">份资料</div></div>'
        f'<div class="stat-box"><div class="num">{n_nodes}</div><div class="lab">个分类节点</div></div>'
        f'<div class="stat-box"><div class="num" style="font-size:1.05rem;padding-top:5px;">{escape(updated)}</div><div class="lab">最近更新</div></div>'
        "</div>",
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="guide-card"><div class="guide-title">📌 使用说明</div><div class="guide-steps">'
        '<div class="guide-step"><div class="step-no">1</div><div><b>选择模块</b>'
        "<p>点击上方「法规 / 规范标准 / 图集 / 规章制度 / 培训资源 / 标准化」进入对应分类。</p></div></div>"
        '<div class="guide-step"><div class="step-no">2</div><div><b>逐级查找</b>'
        "<p>点击子分类逐层缩小范围，也可以直接在顶部搜索框搜索名称或编号。</p></div></div>"
        '<div class="guide-step"><div class="step-no">3</div><div><b>跳转网盘</b>'
        "<p>点击右侧按钮跳转百度网盘分享页，输入页面上的提取码即可在线浏览或下载。</p></div></div>"
        "</div></div>",
        unsafe_allow_html=True,
    )


def render_category(catalog: dict, path: list[str]) -> None:
    tree = catalog.get("tree", [])
    node = find_node(tree, path[-1])
    if node is None:
        st.session_state.path_ids = []
        st.rerun()
    trail = path_nodes(tree, node["id"])

    render_breadcrumb(catalog, trail)

    n_total = len(collect_files(catalog, node["id"], include_children=True))
    st.markdown(
        f"<div class='section-head'><div><div class='kicker'>CATEGORY</div>"
        f"<h2>{module_icon(trail[0]['name'])} {escape(node['name'])}</h2></div>"
        f"<div class='count'>共 {n_total} 份资料</div></div>",
        unsafe_allow_html=True,
    )

    children = node.get("children", [])
    if children:
        st.markdown('<div class="sec-label">子分类</div>', unsafe_allow_html=True)
        for i in range(0, len(children), 5):
            cols = st.columns(5, gap="small")
            for col, child in zip(cols, children[i : i + 5]):
                with col:
                    cnt = len(collect_files(catalog, child["id"], include_children=True))
                    if st.button(f"{child['name']} · {cnt}", key=f"catbtn_{child['id']}", width="stretch"):
                        st.session_state.path_ids = list(path) + [child["id"]]
                        st.rerun()

    if children:
        c1, c2 = st.columns([8, 2.4], vertical_alignment="center")
        with c1:
            st.markdown('<div class="sec-label" style="margin:10px 0 0;">📄 资料列表</div>', unsafe_allow_html=True)
        with c2:
            incl = st.toggle("包含下级分类", key="incl_sub")
    else:
        st.markdown('<div class="sec-label" style="margin:10px 0 0;">📄 资料列表</div>', unsafe_allow_html=True)
        incl = False

    files = collect_files(catalog, node["id"], include_children=bool(incl) and bool(children))
    if not files:
        empty_state()
        return
    for f in files:
        render_file_card(f, catalog)


def render_site(catalog: dict) -> None:
    meta = catalog.get("meta", {})
    title = meta.get("title") or DEFAULT_TITLE
    subtitle = meta.get("subtitle") or DEFAULT_SUBTITLE
    st.markdown(
        '<div class="hero"><div class="eyebrow">DATA SHARING PLATFORM</div>'
        f"<h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div>",
        unsafe_allow_html=True,
    )

    kw = st.text_input(
        "搜索资料",
        key="kw",
        placeholder="🔍 搜索资料名称、文号或关键词，例如：JTG B01、质量管理条例…",
        label_visibility="collapsed",
    ).strip()

    if kw:
        render_search(catalog, kw)
        return

    path = list(st.session_state.path_ids)
    if not path:
        render_home(catalog)
    else:
        render_category(catalog, path)


# ---------------------------------------------------------------------------
# 管理后台：登录弹窗
# ---------------------------------------------------------------------------
def _dismiss_login() -> None:
    st.session_state.show_login = False


@st.dialog("管理员登录", width="small", on_dismiss=_dismiss_login)
def login_dialog() -> None:
    st.caption("请输入管理员账号和密码进入管理模式")
    with st.form("admin_login_form", border=False):
        username = st.text_input("账号", key="login_user", placeholder="管理员账号")
        password = st.text_input("密码", type="password", key="login_pwd", placeholder="管理员密码")
        submitted = st.form_submit_button("登 录", type="primary", width="stretch")
    if submitted:
        catalog = load_catalog()
        admin = catalog.get("admin", {})
        if username.strip() == admin.get("username") and hash_password(password) == admin.get("password_hash"):
            st.session_state.is_admin = True
            st.session_state.show_login = False
            st.session_state.view = "admin"
            flash("success", "登录成功，已进入管理模式。")
            st.rerun()
        else:
            st.error("账号或密码错误，请重试。")


# ---------------------------------------------------------------------------
# 管理后台：级联分类选择器
# ---------------------------------------------------------------------------
def pick_category(catalog: dict, prefix: str):
    """逐级选择分类，返回分类节点 id；未选择一级分类时返回 None。"""
    tree = catalog.get("tree", [])
    if not tree:
        st.info("暂无分类，请先在「分类管理」中创建分类。")
        return None

    top_names = [n["name"] for n in tree]
    lv1 = st.selectbox("一级分类", top_names, index=None, placeholder="请选择一级分类", key=f"{prefix}_lv0")
    if lv1 is None:
        return None

    node = next(n for n in tree if n["name"] == lv1)
    level = 1
    while node.get("children") and level <= 8:
        opts = [f"✔ 就放在「{node['name']}」这一级"] + [c["name"] for c in node["children"]]
        sel = st.selectbox(
            f"下一级分类（第 {level + 1} 级）",
            opts,
            index=0,
            key=f"{prefix}_lv{level}_{node['id']}",
        )
        if sel.startswith("✔"):
            break
        node = next(c for c in node["children"] if c["name"] == sel)
        level += 1
    return node["id"]


# ---------------------------------------------------------------------------
# 管理后台：文件管理
# ---------------------------------------------------------------------------
def admin_add_file(catalog: dict) -> None:
    st.markdown("##### ① 选择资料所属分类")
    cat_id = pick_category(catalog, "addcat")
    if cat_id:
        st.caption("存放位置：" + " › ".join(path_names(catalog, cat_id)))

    st.markdown("##### ② 填写资料信息")
    c1, c2 = st.columns(2)
    name = c1.text_input("文件名称 *", key="add_name", placeholder="例如：公路工程技术标准 JTG B01-2014")
    code = c2.text_input("文号 / 编号", key="add_code", placeholder="例如：JTG B01-2014")
    c3, c4 = st.columns(2)
    year = c3.text_input("年份", key="add_year", placeholder="例如：2014")
    pwd = c4.text_input("百度网盘提取码", key="add_pwd", placeholder="没有提取码可留空")
    url = st.text_input(
        "百度网盘分享链接 *",
        key="add_url",
        placeholder="https://pan.baidu.com/s/1xxxxxxxx",
    )
    note = st.text_input("备注（可选）", key="add_note", placeholder="例如：现行 / 2024 修订版 / 来源：住建部")
    access_label = st.radio(
        "访问方式",
        ["可下载（前台按钮显示「前往百度网盘下载」）", "仅在线浏览（前台按钮显示「在线浏览」）"],
        key="add_access",
        horizontal=True,
    )
    access = "preview" if access_label.startswith("仅在线") else "download"
    st.caption(
        "提示：两种方式都是跳转百度网盘分享页。区别在于前台按钮文字与标识；"
        "百度网盘个人版分享页本身无法真正禁止对方下载，防下载请参考 README 的说明。"
    )

    if st.button("💾 保存并发布", key="add_save", type="primary"):
        if not cat_id:
            st.error("请先选择所属分类（至少选择一级分类）。")
        elif not name.strip():
            st.error("请填写文件名称。")
        elif not url.strip().startswith(("http://", "https://")):
            st.error("请填写正确的百度网盘分享链接（需以 http:// 或 https:// 开头）。")
        else:
            new_file = {
                "id": "f_" + uuid.uuid4().hex[:10],
                "cat_id": cat_id,
                "name": name.strip(),
                "code": code.strip(),
                "year": year.strip(),
                "note": note.strip(),
                "url": url.strip(),
                "pwd": pwd.strip(),
                "access": access,
                "added_at": now_str(),
            }
            catalog.setdefault("files", []).append(new_file)
            status, msg = save_catalog(catalog)
            for k in ("add_name", "add_code", "add_year", "add_pwd", "add_url", "add_note"):
                if k in st.session_state:
                    del st.session_state[k]
            notify_save(status, msg)
            st.rerun()


def admin_manage_files(catalog: dict) -> None:
    files = sorted(
        catalog.get("files", []),
        key=lambda f: (path_names(catalog, f.get("cat_id"))[0], str(f.get("name", ""))),
    )
    if not files:
        st.info("还没有任何资料条目，请先在「➕ 新增文件」中添加。")
        return

    kw = st.text_input("筛选文件", key="mg_kw", placeholder="输入名称、编号或分类关键字筛选…")
    if kw.strip():
        q = kw.strip().lower()
        opts = [
            f
            for f in files
            if q
            in (
                str(f.get("name", ""))
                + str(f.get("code", ""))
                + " ".join(path_names(catalog, f.get("cat_id")))
            ).lower()
        ]
    else:
        opts = files
    if not opts:
        st.warning("没有匹配的文件，换个关键字试试。")
        return

    labels = {
        f["id"]: f"{f.get('name', '未命名')}　｜　{' › '.join(path_names(catalog, f.get('cat_id')))}"
        for f in opts
    }
    fid = st.selectbox(
        "选择要编辑的文件",
        [f["id"] for f in opts],
        format_func=lambda i: labels[i],
        key="mg_sel",
    )
    f = next(x for x in catalog["files"] if x["id"] == fid)
    st.caption("当前分类：" + " › ".join(path_names(catalog, f.get("cat_id"))))

    with st.expander("调整所属分类（不操作则保持当前分类）"):
        new_cat = pick_category(catalog, f"mgcat_{fid}")

    c1, c2 = st.columns(2)
    name = c1.text_input("文件名称 *", value=f.get("name", ""), key=f"mg_name_{fid}")
    code = c2.text_input("文号 / 编号", value=f.get("code", ""), key=f"mg_code_{fid}")
    c3, c4 = st.columns(2)
    year = c3.text_input("年份", value=f.get("year", ""), key=f"mg_year_{fid}")
    pwd = c4.text_input("百度网盘提取码", value=f.get("pwd", ""), key=f"mg_pwd_{fid}")
    url = st.text_input("百度网盘分享链接 *", value=f.get("url", ""), key=f"mg_url_{fid}")
    note = st.text_input("备注（可选）", value=f.get("note", ""), key=f"mg_note_{fid}")
    access_label = st.radio(
        "访问方式",
        ["可下载", "仅在线浏览"],
        index=1 if f.get("access") == "preview" else 0,
        key=f"mg_access_{fid}",
        horizontal=True,
    )

    if st.button("💾 保存修改", key=f"mg_save_{fid}", type="primary"):
        if not name.strip():
            st.error("文件名称不能为空。")
        elif not url.strip().startswith(("http://", "https://")):
            st.error("分享链接需以 http:// 或 https:// 开头。")
        else:
            f.update(
                {
                    "name": name.strip(),
                    "code": code.strip(),
                    "year": year.strip(),
                    "note": note.strip(),
                    "url": url.strip(),
                    "pwd": pwd.strip(),
                    "access": "preview" if access_label == "仅在线浏览" else "download",
                }
            )
            if new_cat:
                f["cat_id"] = new_cat
            status, msg = save_catalog(catalog)
            notify_save(status, msg)
            st.rerun()

    st.divider()
    st.markdown("##### 删除该条目")
    st.caption("只删除平台上的目录记录，不会删除百度网盘里的源文件。")
    confirm = st.checkbox("我确认删除这条资料记录", key=f"mg_delchk_{fid}")
    if st.button("🗑 删除该文件条目", key=f"mg_del_{fid}", disabled=not confirm):
        catalog["files"] = [x for x in catalog["files"] if x["id"] != fid]
        status, msg = save_catalog(catalog)
        if "mg_sel" in st.session_state:
            del st.session_state["mg_sel"]
        notify_save(status, msg)
        st.rerun()


def admin_file_tab(catalog: dict) -> None:
    mode = st.radio(
        "操作",
        ["➕ 新增文件", "✏️ 编辑 / 删除文件"],
        key="file_mode",
        horizontal=True,
        label_visibility="collapsed",
    )
    st.write("")
    if mode.startswith("➕"):
        admin_add_file(catalog)
    else:
        admin_manage_files(catalog)


# ---------------------------------------------------------------------------
# 管理后台：分类管理
# ---------------------------------------------------------------------------
def tree_html(catalog: dict) -> str:
    files = catalog.get("files", [])

    def cnt(nid):
        return sum(1 for f in files if f.get("cat_id") == nid)

    def rec(nodes):
        out = ["<ul class='tree-list'>"]
        for n in nodes:
            c = cnt(n["id"])
            badge = f"<span class='tree-cnt'>{c}</span>" if c else ""
            out.append(f"<li><span class='tree-name'>{escape(n.get('name', ''))}</span>{badge}")
            if n.get("children"):
                out.append(rec(n["children"]))
            out.append("</li>")
        out.append("</ul>")
        return "".join(out)

    return f"<div class='tree-card'>{rec(catalog.get('tree', []))}</div>"


def admin_categories(catalog: dict) -> None:
    tree = catalog.get("tree", [])
    c1, c2 = st.columns([1.0, 1.05], gap="large")

    with c1:
        st.markdown("##### 当前分类结构")
        if tree:
            st.markdown(tree_html(catalog), unsafe_allow_html=True)
            st.caption(f"共 {sum(1 for _ in walk(tree))} 个分类节点；节点右侧数字为该分类直接存放的资料数。")
        else:
            st.info("暂无分类。")

    with c2:
        st.markdown("##### ➕ 新增分类")
        top_flag = st.checkbox("作为新的一级模块（顶级分类）", key="newcat_top")
        parent_id = None
        if not top_flag:
            parent_id = pick_category(catalog, "newcat_parent")
            if parent_id:
                st.caption("新分类将添加在：" + " › ".join(path_names(catalog, parent_id)))
        new_name = st.text_input("新分类名称 *", key="newcat_name", placeholder="例如：公路 / 住建部 / 山东省")
        if st.button("添加分类", key="newcat_btn", type="primary"):
            nm = new_name.strip()
            if not nm:
                st.error("请填写新分类名称。")
            elif top_flag:
                if any(n["name"] == nm for n in tree):
                    st.error("已存在同名的一级分类。")
                else:
                    tree.append({"id": "c_" + uuid.uuid4().hex[:8], "name": nm, "children": []})
                    del st.session_state["newcat_name"]
                    status, msg = save_catalog(catalog)
                    notify_save(status, msg)
                    st.rerun()
            elif parent_id is None:
                st.error("请选择父级分类，或勾选「作为新的一级模块」。")
            else:
                parent = find_node(tree, parent_id)
                if any(ch["name"] == nm for ch in parent.get("children", [])):
                    st.error(f"「{parent['name']}」下已存在同名子分类。")
                else:
                    parent.setdefault("children", []).append(
                        {"id": "c_" + uuid.uuid4().hex[:8], "name": nm, "children": []}
                    )
                    del st.session_state["newcat_name"]
                    status, msg = save_catalog(catalog)
                    notify_save(status, msg)
                    st.rerun()

        st.divider()
        st.markdown("##### ✏️ 重命名 / 删除分类")
        all_nodes = [n for n, _ in walk(tree)]
        if all_nodes:
            sel = st.selectbox(
                "选择分类",
                [n["id"] for n in all_nodes],
                format_func=lambda i: " › ".join(path_names(catalog, i)),
                key="cat_sel",
            )
            node = find_node(tree, sel)
            new_nm = st.text_input("新名称", value=node.get("name", ""), key=f"ren_{sel}")
            if st.button("保存名称", key=f"renbtn_{sel}"):
                nm = new_nm.strip()
                sibs = siblings_of(tree, sel)
                if not nm:
                    st.error("名称不能为空。")
                elif any(s["name"] == nm and s.get("id") != sel for s in sibs):
                    st.error("同级下已存在同名分类。")
                else:
                    node["name"] = nm
                    status, msg = save_catalog(catalog)
                    notify_save(status, msg)
                    st.rerun()

            has_child = bool(node.get("children"))
            here_cnt = sum(1 for f in catalog.get("files", []) if f.get("cat_id") == sel)
            can_del = (not has_child) and here_cnt == 0
            if not can_del:
                reasons = []
                if has_child:
                    reasons.append("包含子分类")
                if here_cnt:
                    reasons.append(f"包含 {here_cnt} 份资料")
                st.caption("⚠ 暂不能删除：该分类" + "、".join(reasons) + "，请先移除后再删除。")
            if st.button("🗑 删除该分类", key=f"delcat_{sel}", disabled=not can_del):
                remove_node(tree, sel)
                if "cat_sel" in st.session_state:
                    del st.session_state["cat_sel"]
                status, msg = save_catalog(catalog)
                notify_save(status, msg)
                st.rerun()
        else:
            st.caption("暂无可管理的分类。")


# ---------------------------------------------------------------------------
# 管理后台：设置
# ---------------------------------------------------------------------------
def admin_settings(catalog: dict) -> None:
    meta = catalog.get("meta", {})
    c1, c2 = st.columns(2, gap="large")

    with c1:
        st.markdown("##### 🏷 平台名称")
        t = st.text_input("平台标题", value=meta.get("title") or DEFAULT_TITLE, key="set_title")
        sub = st.text_input("副标题", value=meta.get("subtitle") or DEFAULT_SUBTITLE, key="set_sub")
        if st.button("保存平台信息", key="set_title_btn"):
            if not t.strip():
                st.error("标题不能为空。")
            else:
                meta["title"] = t.strip()
                meta["subtitle"] = sub.strip()
                catalog["meta"] = meta
                status, msg = save_catalog(catalog)
                notify_save(status, msg)
                st.rerun()

        st.divider()
        st.markdown("##### 🔑 修改管理员密码")
        old = st.text_input("当前密码", type="password", key="pwd_old")
        new1 = st.text_input("新密码（至少 6 位）", type="password", key="pwd_new1")
        new2 = st.text_input("确认新密码", type="password", key="pwd_new2")
        if st.button("更新密码", key="pwd_btn"):
            admin = catalog.get("admin", {})
            if hash_password(old) != admin.get("password_hash"):
                st.error("当前密码不正确。")
            elif len(new1) < 6:
                st.error("新密码至少 6 位。")
            elif new1 != new2:
                st.error("两次输入的新密码不一致。")
            else:
                admin["password_hash"] = hash_password(new1)
                status, msg = save_catalog(catalog)
                notify_save(status, msg)
                st.rerun()

    with c2:
        st.markdown("##### ☁️ 数据存储状态")
        gh = get_github_cfg()
        if gh:
            st.success(
                "已配置 GitHub 自动同步：后台每次保存都会自动提交到仓库，"
                "Streamlit Cloud 会自动拉取最新数据，无需重新上传代码。"
            )
            st.markdown(
                f"""- 仓库：`{gh['repo']}`
- 分支：`{gh['branch']}`
- 数据文件：`{gh['path']}`"""
            )
        else:
            st.warning("当前为本地存储模式：修改只写入本机 data/catalog.json。")
            st.markdown(
                "部署到 Streamlit Community Cloud 后，请在该应用的 **Settings → Secrets** 中填入以下配置，"
                "否则网页上的修改在应用休眠重启后会丢失："
            )
            st.code(
                '''[github]
token = "github_pat_xxxxxxxx"
repo = "你的GitHub用户名/仓库名"
branch = "main"
path = "data/catalog.json"''',
                language="toml",
            )
        st.caption(f"管理员账号：{catalog.get('admin', {}).get('username', '—')}　｜　最后保存时间：{meta.get('updated_at') or '—'}")
        st.caption("说明：管理员密码以 SHA-256 摘要保存，不保存明文。")


# ---------------------------------------------------------------------------
# 管理后台入口
# ---------------------------------------------------------------------------
def render_admin(catalog: dict) -> None:
    st.markdown(
        "<div class='admin-head'><h2>🛠 管理后台</h2>"
        "<p>在网页上直接维护分类与资料条目，保存后前台立即生效；无需改代码、无需手动上传 GitHub。</p></div>",
        unsafe_allow_html=True,
    )
    tab_files, tab_cats, tab_set = st.tabs(["📄 文件管理", "🗂 分类管理", "⚙️ 设置"])
    with tab_files:
        admin_file_tab(catalog)
    with tab_cats:
        admin_categories(catalog)
    with tab_set:
        admin_settings(catalog)


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------
def main() -> None:
    init_state()
    catalog = load_catalog()

    render_topbar(catalog)
    show_flash()

    if st.session_state.is_admin and st.session_state.view == "admin":
        render_admin(catalog)
    else:
        render_site(catalog)

    if st.session_state.show_login and not st.session_state.is_admin:
        login_dialog()


if __name__ == "__main__":
    main()
